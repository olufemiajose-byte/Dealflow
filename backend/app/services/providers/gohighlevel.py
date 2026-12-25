"""GoHighLevel: contacts, opportunities, pipelines, and conversations."""
from __future__ import annotations

from .common import as_float, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

BASE = "https://services.leadconnectorhq.com"
PAGE_SIZE = 100


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Version": "2021-07-28", "Accept": "application/json"}


def fetch_gohighlevel_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    headers = _headers(token)
    location_id = creds.get("location_id") or creds.get("locationId")
    records: list[dict] = []
    if not location_id:
        users = request_json("GET", f"{BASE}/users/", headers=headers)
        for user in users.get("users") or []:
            loc = user.get("locationId") or ((user.get("roles") or {}).get("locationIds") or [None])[0]
            if loc:
                location_id = loc
                break
    params_base = {"limit": PAGE_SIZE}
    if location_id:
        params_base["locationId"] = location_id

    start_after = (cursor or {}).get("contact_after")
    for _ in range(MAX_PAGES):
        params = dict(params_base)
        if start_after:
            params["startAfterId"] = start_after
        body = request_json("GET", f"{BASE}/contacts/", headers=headers, params=params)
        rows = body.get("contacts") or []
        for item in rows:
            records.append(record("contact", item.get("id"), {
                "email": item.get("email"),
                "first_name": item.get("firstName"),
                "last_name": item.get("lastName"),
                "phone": item.get("phone"),
                "tags": item.get("tags"),
                "date_added": item.get("dateAdded"),
                "source": item.get("source"),
            }))
        if len(rows) < PAGE_SIZE:
            break
        start_after = rows[-1].get("id")

    opp_after = None
    for _ in range(MAX_PAGES):
        params = dict(params_base)
        if opp_after:
            params["startAfterId"] = opp_after
        body = request_json("GET", f"{BASE}/opportunities/search", headers=headers, params=params)
        rows = body.get("opportunities") or []
        for item in rows:
            records.append(record("opportunity", item.get("id"), {
                "name": item.get("name"),
                "amount": as_float(item.get("monetaryValue") or item.get("value")),
                "stage": item.get("pipelineStageId") or item.get("status"),
                "status": item.get("status"),
                "pipeline": item.get("pipelineId"),
                "contact_id": item.get("contactId"),
                "updated_at": item.get("updatedAt"),
            }))
        if len(rows) < PAGE_SIZE:
            break
        opp_after = rows[-1].get("id")

    pipes = request_json("GET", f"{BASE}/opportunities/pipelines", headers=headers, params={"locationId": location_id} if location_id else None)
    for pipe in pipes.get("pipelines") or []:
        records.append(record("pipeline", pipe.get("id"), {
            "name": pipe.get("name"),
            "stages": pipe.get("stages") or [],
        }))

    conv = request_json("GET", f"{BASE}/conversations/search", headers=headers, params=params_base)
    for item in conv.get("conversations") or []:
        records.append(record("conversation", item.get("id"), {
            "contact_id": item.get("contactId"),
            "type": item.get("type"),
            "last_message": item.get("lastMessageBody"),
            "unread": item.get("unreadCount"),
            "updated_at": item.get("lastMessageDate") or item.get("dateUpdated"),
        }))
    return records, next_cursor("gohighlevel", cursor, location_id=location_id)
