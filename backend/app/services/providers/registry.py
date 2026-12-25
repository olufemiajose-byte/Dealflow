"""Dispatch deep sync to the native adapter for every catalog provider."""
from __future__ import annotations

from .calendly import fetch_calendly_records
from .close import fetch_close_records
from .ga4 import fetch_ga4_records
from .gmail import fetch_gmail_records
from .gohighlevel import fetch_gohighlevel_records
from .google_ads import fetch_google_ads_records
from .google_calendar import fetch_google_calendar_records
from .google_drive import fetch_google_drive_records
from .hubspot import fetch_hubspot_records
from .meta_ads import fetch_meta_ads_records
from .notion import fetch_notion_records
from .outlook import fetch_outlook_records
from .posthog import fetch_posthog_records
from .quickbooks import fetch_quickbooks_records
from .salesforce import fetch_salesforce_records
from .slack import fetch_slack_records
from .stripe import fetch_stripe_records
from .twilio_provider import fetch_twilio_records
from .whop import fetch_whop_records
from .xero import fetch_xero_records

FETCHERS = {
    "stripe": fetch_stripe_records,
    "hubspot": fetch_hubspot_records,
    "quickbooks": fetch_quickbooks_records,
    "gmail": fetch_gmail_records,
    "meta_ads": fetch_meta_ads_records,
    "google_ads": fetch_google_ads_records,
    "ga4": fetch_ga4_records,
    "posthog": fetch_posthog_records,
    "gohighlevel": fetch_gohighlevel_records,
    "salesforce": fetch_salesforce_records,
    "close": fetch_close_records,
    "whop": fetch_whop_records,
    "xero": fetch_xero_records,
    "slack": fetch_slack_records,
    "outlook": fetch_outlook_records,
    "twilio": fetch_twilio_records,
    "notion": fetch_notion_records,
    "calendly": fetch_calendly_records,
    "google_drive": fetch_google_drive_records,
    "google_calendar": fetch_google_calendar_records,
}


def fetch_provider_records(provider: str, creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    fetcher = FETCHERS.get(provider)
    if not fetcher:
        return [], cursor or {}
    return fetcher(creds, cursor)
