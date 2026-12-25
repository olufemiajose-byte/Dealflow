"""Native provider adapters for deep, paginated, incremental ingestion."""
from .capabilities import provider_capability, remaining_provider_status
from .gmail import fetch_gmail_records, gmail_scopes
from .hubspot import fetch_hubspot_records
from .quickbooks import fetch_quickbooks_records
from .registry import FETCHERS, fetch_provider_records
from .stripe import fetch_stripe_records

__all__ = [
    "FETCHERS",
    "fetch_gmail_records",
    "fetch_hubspot_records",
    "fetch_provider_records",
    "fetch_quickbooks_records",
    "fetch_stripe_records",
    "gmail_scopes",
    "provider_capability",
    "remaining_provider_status",
]
