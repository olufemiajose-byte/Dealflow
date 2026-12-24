"""HubSpot deep ingestion: contacts, deals, pipelines, engagements."""
from __future__ import annotations

from typing import Any

from .http import MAX_PAGES, request_json

PAGE_SIZE = 100
CONTACT_PROPS = "email,firstname,lastname,phone,hs_lead_status,createdate,lastmodifieddate,notes_last_updated"
DEAL_PROPS = "dealname,amount,dealstage,pipeline,closedate,hs_lastmodifieddate,notes_last_updated,hs_analytics_source"


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _page_objects(token: str, object_type: str, properties: str, after: str | None) -> tuple[list[dict], str | None, bool]:
    params: dict[str, Any] = {"limit": PAGE_SIZE, "properties": properties}
    if after:
        params["after"] = after
    body = request_json(
        "GET",
        f"https://api.hubapi.com/crm/v3/objects/{object_type}",
        headers=_headers(token),
        params=params,
    )
    results = body.get("results") or []
    nxt = ((body.get("paging") or {}).get("next") or {}).get("after")
    return results, nxt, not bool(nxt)


def fetch_hubspot_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = creds.get("access_token") or creds.get("api_key")
    if not token:
        return [], cursor or {}
    cursor = dict(cursor or {})
    since_ms = cursor.get("since_ms")
    records: list[dict] = []
    max_modified = int(since_ms or 0)

    def _modified(props: dict) -> int:
        raw = props.get("hs_lastmodifieddate") or props.get("lastmodifieddate") or props.get("createdate") or 0
        try:
            if isinstance(raw, str) and raw.isdigit():
                return int(raw)
            if isinstance(raw, (int, float)):
                return int(raw)
            from datetime import datetime
            return int(datetime.fromisoformat(str(raw).replace("Z", "+00:00")).timestamp() * 1000)
        except Exception:
            return 0

    for object_type, record_type, props in (
        ("contacts", "contact", CONTACT_PROPS),
        ("deals", "deal", DEAL_PROPS),
    ):
        after = None
        for _ in range(MAX_PAGES):
            page, after, done = _page_objects(token, object_type, props, after)
            for item in page:
                properties = item.get("properties") or {}
                modified = _modified(properties)
                if since_ms and modified and modified < int(since_ms):
                    continue
                payload = dict(properties)
                if record_type == "deal":
                    try:
                        payload["amount"] = float(properties.get("amount") or 0)
                    except (TypeError, ValueError):
                        payload["amount"] = 0.0
                    payload["stage"] = properties.get("dealstage")
                    payload["close_date"] = properties.get("closedate")
                    payload["last_activity"] = properties.get("notes_last_updated") or properties.get("hs_lastmodifieddate")
                    payload["pipeline"] = properties.get("pipeline")
                records.append({
                    "record_type": record_type,
                    "external_id": str(item.get("id")),
                    "payload": payload,
                })
                max_modified = max(max_modified, modified)
            if done:
                break

    pipelines = request_json(
        "GET",
        "https://api.hubapi.com/crm/v3/pipelines/deals",
        headers=_headers(token),
    )
    for pipe in pipelines.get("results") or []:
        records.append({
            "record_type": "pipeline",
            "external_id": str(pipe.get("id")),
            "payload": {
                "label": pipe.get("label"),
                "stages": [
                    {"id": s.get("id"), "label": s.get("label"), "display_order": s.get("displayOrder")}
                    for s in (pipe.get("stages") or [])
                ],
            },
        })

    after = None
    for _ in range(MAX_PAGES):
        params: dict[str, Any] = {"limit": PAGE_SIZE}
        if after:
            params["after"] = after
        try:
            body = request_json(
                "GET",
                "https://api.hubapi.com/crm/v3/objects/emails",
                headers=_headers(token),
                params={**params, "properties": "hs_timestamp,hs_email_subject,hs_email_status,hs_email_direction"},
            )
        except Exception:
            body = {"results": []}
        results = body.get("results") or []
        for item in results:
            props = item.get("properties") or {}
            records.append({
                "record_type": "engagement",
                "external_id": str(item.get("id")),
                "payload": {
                    "kind": "email",
                    "subject": props.get("hs_email_subject"),
                    "status": props.get("hs_email_status"),
                    "direction": props.get("hs_email_direction"),
                    "timestamp": props.get("hs_timestamp"),
                },
            })
        nxt = ((body.get("paging") or {}).get("next") or {}).get("after")
        if not nxt:
            break
        after = nxt

    # Calls / meetings / notes as engagements when the portal exposes them.
    for object_type, kind in (("calls", "call"), ("meetings", "meeting"), ("notes", "note"), ("tasks", "task")):
        after = None
        for _ in range(MAX_PAGES):
            params = {"limit": PAGE_SIZE}
            if after:
                params["after"] = after
            try:
                body = request_json(
                    "GET",
                    f"https://api.hubapi.com/crm/v3/objects/{object_type}",
                    headers=_headers(token),
                    params=params,
                )
            except Exception:
                break
            for item in body.get("results") or []:
                props = item.get("properties") or {}
                records.append({
                    "record_type": "engagement",
                    "external_id": f"{kind}:{item.get('id')}",
                    "payload": {"kind": kind, **props},
                })
            nxt = ((body.get("paging") or {}).get("next") or {}).get("after")
            if not nxt:
                break
            after = nxt

    return records, {"since_ms": max_modified or since_ms, "provider": "hubspot"}
