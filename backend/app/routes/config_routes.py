"""Public app configuration for the frontend. Only what a browser needs."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ..config import get_settings
from ..db import q1

router = APIRouter(prefix="/api", tags=["config"])


@router.get("/config")
def app_config():
    s = get_settings()
    return {
        "auth_mode": s.auth_mode,
        "supabase_url": s.supabase_url,
        "supabase_anon_key": s.supabase_anon_key,
        "mapbox_token": s.mapbox_token,
        "sentry_dsn_frontend": s.sentry_dsn_frontend,
        "datatree_mock": s.datatree_mock,
        "ai_mock": s.ai_mock or not (s.anthropic_api_key or s.openai_api_key or s.xai_api_key),
    }


@router.get("/health")
def health():
    try:
        row = q1("select 1 as ok")
        if not row:
            return JSONResponse({"ok": False, "db": "unreachable"}, status_code=503)
        return {"ok": True, "db": "ok"}
    except Exception:
        return JSONResponse({"ok": False, "db": "unreachable"}, status_code=503)
