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

    # Billing (Stripe). Secondary fallback for membership checkout.
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_id_pro: str = ""
    stripe_membership_price_id: str = ""

    # Membership checkout (Whop). Primary $1,000/month enrollment path.
    whop_company_id: str = ""
    whop_plan_id: str = ""
    whop_checkout_url: str = ""
    whop_api_key: str = ""
    whop_webhook_secret: str = ""

    # Jobs
    cron_secret: str = ""
    worker_poll_seconds: int = 60

    # Credential encryption. CONNECTOR_SECRET is preferred; APP_SECRET is the fallback.
    connector_secret: str = ""

    # Chat fallbacks
    openai_api_key: str = ""
    xai_api_key: str = ""

    # Telephony
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    twilio_messaging_service_sid: str = ""
    telephony_mock: bool = True

    # Native OAuth apps
    hubspot_client_id: str = ""
    hubspot_client_secret: str = ""
    quickbooks_client_id: str = ""
    quickbooks_client_secret: str = ""
    xero_client_id: str = ""
    xero_client_secret: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""
    meta_app_id: str = ""
    meta_app_secret: str = ""
    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""
    slack_client_id: str = ""
    slack_client_secret: str = ""
    salesforce_client_id: str = ""
    salesforce_client_secret: str = ""
    notion_client_id: str = ""
    notion_client_secret: str = ""
    calendly_client_id: str = ""
    calendly_client_secret: str = ""

    # Two-way proactivity
    meta_whatsapp_token: str = ""
    meta_whatsapp_phone_id: str = ""
    meta_whatsapp_verify_token: str = ""
    imessage_bridge_url: str = ""
    imessage_bridge_token: str = ""
    resend_api_key: str = ""
    email_from: str = ""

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
