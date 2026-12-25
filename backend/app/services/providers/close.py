"""Close CRM: paginated leads, opportunities, and activities."""
from __future__ import annotations

from .common import as_float, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

PAGE_SIZE = 100
BASE = "https://api.close.com/api/v1"


def _pages(api_key: str, path: str) -> list[dict]:
    rows: list[dict] = []
    skip = 0
    for _ in range(MAX_PAGES):
        body = request_json(
            "GET",
            f"{BASE}{path}",
            auth=(api_key, ""),
            params={"_limit": PAGE_SIZE, "_skip": skip},
        )
        chunk = body.get("data") or []
        rows.extend(chunk)
        if not body.get("has_more") or len(chunk) < PAGE_SIZE:
            break
        skip += PAGE_SIZE
    return rows


def fetch_close_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    api_key = token_of(creds)
    if not api_key:
        return [], cursor or {}
    records: list[dict] = []
    for item in _pages(api_key, "/lead/"):
        records.append(record("lead", item.get("id"), {
            "name": item.get("display_name") or item.get("name"),
            "status": item.get("status_label") or item.get("status_id"),
            "contacts": len(item.get("contacts") or []),
            "updated": item.get("date_updated"),
        }))
    for item in _pages(api_key, "/opportunity/"):
        records.append(record("opportunity", item.get("id"), {
            "name": item.get("note") or item.get("lead_name"),
            "amount": as_float(item.get("value")) / 100.0 if item.get("value") and as_float(item.get("value")) > 1000 else as_float(item.get("value")),
            "status": item.get("status_label") or item.get("status_type"),
            "stage": item.get("status_label"),
            "lead_id": item.get("lead_id"),
            "close_date": item.get("date_won"),
        }))
    for item in _pages(api_key, "/activity/"):
        records.append(record("activity", item.get("id"), {
            "kind": item.get("_type") or item.get("type"),
            "lead_id": item.get("lead_id"),
            "user_id": item.get("user_id"),
            "date": item.get("date_created") or item.get("activity_at"),
            "subject": item.get("subject"),
        }))
    return records, next_cursor("close", cursor, synced=True)
