"""PostHog: paginated events, funnels, and conversion cohorts."""
from __future__ import annotations

from .common import as_float, bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

PAGE_SIZE = 100


def _host(creds: dict) -> str:
    return str(creds.get("host") or "https://app.posthog.com").rstrip("/")


def fetch_posthog_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    host = _host(creds)
    headers = bearer(token)
    cursor = dict(cursor or {})
    records: list[dict] = []
    projects = request_json("GET", f"{host}/api/projects/", headers=headers)
    project_rows = projects.get("results") if isinstance(projects, dict) else projects
    project_id = creds.get("project_id") or cursor.get("project_id")
    for item in project_rows or []:
        if not isinstance(item, dict):
            continue
        records.append(record("project", item.get("id") or item.get("uuid"), {
            "name": item.get("name"),
            "uuid": item.get("uuid"),
        }))
        if not project_id:
            project_id = item.get("id")
    if not project_id:
        return records, next_cursor("posthog", cursor)

    offset = int(cursor.get("event_offset") or 0)
    fetched_events = 0
    for _ in range(MAX_PAGES):
        body = request_json(
            "GET",
            f"{host}/api/projects/{project_id}/events/",
            headers=headers,
            params={"limit": PAGE_SIZE, "offset": offset},
        )
        rows = body.get("results") or []
        for item in rows:
            props = item.get("properties") or {}
            records.append(record("event", item.get("id") or item.get("uuid"), {
                "event": item.get("event"),
                "distinct_id": item.get("distinct_id"),
                "timestamp": item.get("timestamp"),
                "current_url": props.get("$current_url"),
                "pathname": props.get("$pathname"),
            }))
        fetched_events += len(rows)
        if len(rows) < PAGE_SIZE:
            break
        offset += PAGE_SIZE

    insights = request_json(
        "GET",
        f"{host}/api/projects/{project_id}/insights/",
        headers=headers,
        params={"limit": 50},
    )
    for item in insights.get("results") or []:
        filters = item.get("filters") or {}
        records.append(record("funnel", item.get("id") or item.get("short_id"), {
            "name": item.get("name"),
            "insight": item.get("insight") or filters.get("insight"),
            "events": filters.get("events"),
            "result": item.get("result"),
        }))

    cohorts = request_json(
        "GET",
        f"{host}/api/projects/{project_id}/cohorts/",
        headers=headers,
        params={"limit": 50},
    )
    for item in cohorts.get("results") or []:
        records.append(record("cohort", item.get("id"), {
            "name": item.get("name"),
            "count": as_float(item.get("count")),
            "is_static": item.get("is_static"),
        }))
    return records, next_cursor("posthog", cursor, project_id=project_id, event_offset=0, events=fetched_events)
