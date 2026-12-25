"""Gmail readonly metadata sync with unanswered-thread metrics."""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

from .http import MAX_PAGES, request_json

PAGE_SIZE = 50
GMAIL_SCOPES = "openid email profile https://www.googleapis.com/auth/gmail.readonly"


def gmail_scopes() -> str:
    return GMAIL_SCOPES


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _header_map(payload: dict) -> dict[str, str]:
    out = {}
    for item in (payload.get("headers") or []):
        name = (item.get("name") or "").lower()
        if name:
            out[name] = item.get("value") or ""
    return out


def _parse_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).astimezone(timezone.utc).isoformat()
    except Exception:
        return value


def fetch_gmail_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = creds.get("access_token")
    if not token:
        return [], cursor or {}
    cursor = dict(cursor or {})
    page_token = None
    records: list[dict] = []
    unanswered = 0
    response_hours: list[float] = []
    seen_threads = 0

    for _ in range(MAX_PAGES):
        params: dict[str, Any] = {"maxResults": PAGE_SIZE}
        if page_token:
            params["pageToken"] = page_token
        if cursor.get("q"):
            params["q"] = cursor["q"]
        listing = request_json(
            "GET",
            "https://gmail.googleapis.com/gmail/v1/users/me/threads",
            headers=_headers(token),
            params=params,
        )
        threads = listing.get("threads") or []
        for thread in threads:
            thread_id = thread.get("id")
            if not thread_id:
                continue
            detail = request_json(
                "GET",
                f"https://gmail.googleapis.com/gmail/v1/users/me/threads/{thread_id}",
                headers=_headers(token),
                params={"format": "metadata", "metadataHeaders": ["From", "To", "Subject", "Date"]},
            )
            messages = detail.get("messages") or []
            parsed_messages = []
            for msg in messages:
                headers = _header_map(msg.get("payload") or {})
                parsed_messages.append({
                    "id": msg.get("id"),
                    "from": headers.get("from"),
                    "to": headers.get("to"),
                    "subject": headers.get("subject"),
                    "date": _parse_date(headers.get("date")),
                    "label_ids": msg.get("labelIds") or [],
                    "internal_date": msg.get("internalDate"),
                })
                records.append({
                    "record_type": "email",
                    "external_id": str(msg.get("id")),
                    "payload": {
                        "thread_id": thread_id,
                        "from": headers.get("from"),
                        "to": headers.get("to"),
                        "subject": headers.get("subject"),
                        "date": _parse_date(headers.get("date")),
                        "label_ids": msg.get("labelIds") or [],
                    },
                })
            seen_threads += 1
            last = parsed_messages[-1] if parsed_messages else {}
            last_labels = set(last.get("label_ids") or [])
            inbound_last = "SENT" not in last_labels
            if inbound_last and parsed_messages:
                unanswered += 1
            if len(parsed_messages) >= 2:
                try:
                    first_in = next(m for m in parsed_messages if "SENT" not in set(m.get("label_ids") or []))
                    first_out = next(
                        (m for m in parsed_messages if "SENT" in set(m.get("label_ids") or []) and (m.get("internal_date") or "0") >= (first_in.get("internal_date") or "0")),
                        None,
                    )
                    if first_out and first_in.get("internal_date") and first_out.get("internal_date"):
                        delta_ms = int(first_out["internal_date"]) - int(first_in["internal_date"])
                        if delta_ms >= 0:
                            response_hours.append(delta_ms / 3_600_000)
                except StopIteration:
                    pass
            records.append({
                "record_type": "thread",
                "external_id": str(thread_id),
                "payload": {
                    "threadId": thread_id,
                    "subject": (parsed_messages[0].get("subject") if parsed_messages else None),
                    "from": (parsed_messages[0].get("from") if parsed_messages else None),
                    "to": (parsed_messages[0].get("to") if parsed_messages else None),
                    "date": (parsed_messages[-1].get("date") if parsed_messages else None),
                    "message_count": len(parsed_messages),
                    "unanswered": inbound_last,
                    "messages": parsed_messages,
                },
            })
        page_token = listing.get("nextPageToken")
        if not page_token:
            break

    avg_response = round(sum(response_hours) / len(response_hours), 2) if response_hours else None
    records.append({
        "record_type": "email_metrics",
        "external_id": "gmail:response_metrics",
        "payload": {
            "thread_count": seen_threads,
            "unanswered_threads": unanswered,
            "avg_response_hours": avg_response,
            "responded_threads": len(response_hours),
            "computed_at": datetime.now(timezone.utc).isoformat(),
        },
    })
    return records, {"provider": "gmail", "synced_threads": seen_threads}
