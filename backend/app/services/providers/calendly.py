"""Calendly: scheduled events, no-shows, and booking rates."""
from __future__ import annotations

from .common import bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

API = "https://api.calendly.com"


def fetch_calendly_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    headers = bearer(token)
    me = request_json("GET", f"{API}/users/me", headers=headers)
    user_uri = ((me.get("resource") or {}).get("uri"))
    records: list[dict] = []
    page_token = None
    scheduled = cancelled = 0
    for _ in range(MAX_PAGES):
        params = {"user": user_uri, "count": 100}
        if page_token:
            params["page_token"] = page_token
        body = request_json("GET", f"{API}/scheduled_events", headers=headers, params=params)
        for item in body.get("collection") or []:
            status = str(item.get("status") or "").lower()
            if status == "canceled":
                cancelled += 1
            else:
                scheduled += 1
            uuid = str(item.get("uri") or "").rstrip("/").split("/")[-1]
            records.append(record("scheduled_event", uuid, {
                "name": item.get("name"),
                "status": item.get("status"),
                "start": item.get("start_time"),
                "end": item.get("end_time"),
                "event_type": item.get("event_type"),
                "location": item.get("location"),
            }))
            invitees = request_json("GET", f"{API}/scheduled_events/{uuid}/invitees", headers=headers, params={"count": 100})
            for inv in invitees.get("collection") or []:
                no_show = bool(inv.get("no_show") or ((inv.get("no_show") or {}) if isinstance(inv.get("no_show"), dict) else False))
                records.append(record("invitee", inv.get("uri") or inv.get("email"), {
                    "event_id": uuid,
                    "email": inv.get("email"),
                    "status": inv.get("status"),
                    "no_show": no_show,
                    "created": inv.get("created_at"),
                }))
        page_token = ((body.get("pagination") or {}).get("next_page_token"))
        if not page_token:
            break
    total = scheduled + cancelled
    records.append(record("booking_metrics", "calendly:booking", {
        "scheduled": scheduled,
        "cancelled": cancelled,
        "booking_rate": round(scheduled / total, 4) if total else 0.0,
        "no_show_events": cancelled,
    }))
    return records, next_cursor("calendly", cursor, user=user_uri)
