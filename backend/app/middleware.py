"""Security headers, rate limiting, structured logging."""
import json
import logging
import sys
import time
import jwt as pyjwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from .config import get_settings


# Structured logging -----------------------------------------------------------

class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        for key in ("path", "method", "status", "duration_ms", "user_id", "org_id"):
            if hasattr(record, key):
                entry[key] = getattr(record, key)
        return json.dumps(entry)


def setup_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)


access_log = logging.getLogger("dealflow.access")


# Rate limiting ----------------------------------------------------------------
# Postgres sliding one-minute window so limits hold across web instances.

def _allow(key: str, limit: int, window_seconds: int = 60) -> bool:
    from .db import execute, q1
    try:
        execute("delete from rate_limit_hits where hit_at < now() - make_interval(secs => %s)", (window_seconds,))
        row = q1("select count(*) as n from rate_limit_hits where bucket = %s and hit_at >= now() - make_interval(secs => %s)", (key, window_seconds))
        if int((row or {}).get("n") or 0) >= limit:
            return False
        execute("insert into rate_limit_hits (bucket) values (%s)", (key,))
        return True
    except Exception:
        return True


def _token_sub(request: Request) -> str | None:
    authz = request.headers.get("authorization", "")
    if not authz.lower().startswith("bearer "):
        return None
    try:
        claims = pyjwt.decode(authz.split(" ", 1)[1], options={"verify_signature": False})
        return claims.get("sub")
    except Exception:
        return None


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        s = get_settings()
        path = request.url.path
        if path.startswith("/api"):
            ip = request.client.host if request.client else "unknown"
            if not _allow(f"ip:{ip}", s.rate_limit_per_ip):
                return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
            sub = _token_sub(request)
            if sub:
                if not _allow(f"user:{sub}", s.rate_limit_per_user):
                    return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
                if (path.startswith("/api/ai") or path.startswith("/api/onboarding/interview")) and \
                        not _allow(f"ai:{sub}", s.rate_limit_ai_per_user):
                    return JSONResponse({"detail": "AI rate limit exceeded. Give it a minute."}, status_code=429)
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(self), geolocation=()")
        response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline' https://api.mapbox.com; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://api.mapbox.com; "
            "img-src 'self' data: blob: https:; connect-src 'self' https: wss:; "
            "font-src 'self' data: https://fonts.gstatic.com; worker-src 'self' blob:; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
        return response


class AccessLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start = time.monotonic()
        response = await call_next(request)
        if request.url.path.startswith("/api"):
            access_log.info(
                "request",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                    "status": response.status_code,
                    "duration_ms": round((time.monotonic() - start) * 1000, 1),
                    "user_id": _token_sub(request),
                },
            )
        return response
