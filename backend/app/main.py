"""DealFlow. An intelligent operating partner for established businesses.

FastAPI application entry. One codebase, configuration not generation.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .middleware import (
    AccessLogMiddleware, RateLimitMiddleware, SecurityHeadersMiddleware, setup_logging,
)
from .routes import (
    admin, ai, auth_routes, briefings, campaigns, config_routes, crm, deals,
    documents, knowledge, kpis, onboarding, orgs, properties, telephony,
    webhooks, billing, tiles, platform, funnel,
)

setup_logging()

settings = get_settings()

if settings.sentry_dsn_backend:
    import sentry_sdk
    sentry_sdk.init(
        dsn=settings.sentry_dsn_backend,
        environment=settings.app_env,
        traces_sample_rate=0.1,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    from .db import pool
    from .services.security import require_connector_secret
    require_connector_secret()
    pool()  # open the pool at boot so a bad DATABASE_URL fails fast
    yield


app = FastAPI(
    title="DealFlow",
    description="DealFlow is an intelligent operating partner for established businesses.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(AccessLogMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin] if settings.frontend_origin != "*" else ["*"],
    allow_credentials=settings.frontend_origin != "*",
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (
    config_routes, auth_routes, orgs, deals, crm, properties, documents,
    campaigns, onboarding, briefings, ai, knowledge, kpis, admin, telephony,
    webhooks, billing, tiles, platform, funnel,
):
    app.include_router(module.router)


# Serve the built frontend when present, with SPA fallback. Render runs this
# as one web service; a separate static site works too.
import pathlib

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

_dist = pathlib.Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _dist.exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        candidate = _dist / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")
