"""Honest capability reporting. Auth is not the same as deep sync."""
from __future__ import annotations

DEEP_SYNC = {
    "stripe", "hubspot", "quickbooks", "gmail",
    "meta_ads", "google_ads", "ga4", "posthog",
    "gohighlevel", "salesforce", "close", "whop", "xero",
    "slack", "outlook", "twilio", "notion", "calendly",
    "google_drive", "google_calendar",
}
API_KEY_AUTH = {
    "stripe", "hubspot", "gohighlevel", "close", "posthog", "slack", "whop", "twilio",
}
OAUTH_AUTH = {
    "quickbooks", "xero", "hubspot", "salesforce", "meta_ads", "google_ads", "ga4",
    "gmail", "outlook", "slack", "google_drive", "notion", "google_calendar", "calendly",
}
CSV_IMPORT = {
    "stripe", "quickbooks", "xero", "hubspot", "gohighlevel", "close", "salesforce",
    "gmail", "outlook",
}
SHALLOW_SYNC: set[str] = set()


def provider_capability(provider: str) -> dict:
    deep = provider in DEEP_SYNC
    shallow = provider in SHALLOW_SYNC
    return {
        "provider": provider,
        "oauth": provider in OAUTH_AUTH,
        "api_key": provider in API_KEY_AUTH,
        "deep_sync": deep,
        "shallow_sync": shallow,
        "csv_import": provider in CSV_IMPORT or True,
        "sync_mode": "deep" if deep else "shallow" if shallow else "none",
        "detail": (
            "Deep paginated sync is implemented for this provider."
            if deep else
            "A thin record list can be fetched. This is not a full historical sync."
            if shallow else
            "Authentication may succeed. DealFlow will not claim records were synced until a real fetch exists. CSV import remains available."
        ),
    }


def remaining_provider_status(providers: list[str]) -> list[dict]:
    return [provider_capability(p) for p in providers if p not in DEEP_SYNC]
