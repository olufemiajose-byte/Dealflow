"""Environment configuration. The backend holds every third-party key.

The frontend receives only what a browser legitimately needs: the auth mode,
the Supabase URL and anon key, the Mapbox public token, and the frontend
Sentry DSN. Nothing else crosses the wire.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Core
    app_env: str = "development"
    app_secret: str = "change-me-in-production"
    database_url: str = "postgresql://dealflow:dealflow@localhost:5432/dealflow"
    frontend_origin: str = "*"

    # Auth. "dev" issues local JWTs from our own endpoints so the whole app
    # runs with nothing but Postgres. "supabase" verifies Supabase Auth JWTs
    # (email/password and Google OAuth handled by Supabase).
    auth_mode: str = "dev"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    # AI
    anthropic_api_key: str = ""
    ai_mock: bool = False
    model_reasoning: str = "claude-opus-5"
    model_drafting: str = "claude-sonnet-5"

    # Data connectors
    datatree_api_key: str = ""
    datatree_mock: bool = True
    datatree_base_url: str = "https://dtapiuat.datatree.com"
    regrid_api_key: str = ""
    propstream_api_key: str = ""
    lob_api_key: str = ""

    # Maps
    mapbox_token: str = ""

    # Observability
    sentry_dsn_backend: str = ""
    sentry_dsn_frontend: str = ""

    # Public base URL of the deployed app (Twilio webhooks, Stripe redirects)
    app_base_url: str = ""

    # Billing (Stripe). Code-complete; activates when keys are set.
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_id_pro: str = ""
    stripe_membership_price_id: str = ""

    # Jobs
    cron_secret: str = ""

    # Rate limits (requests per minute)
    rate_limit_per_ip: int = 240
    rate_limit_per_user: int = 120
    rate_limit_ai_per_user: int = 20

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
