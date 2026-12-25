"""Notion: databases and SOP pages."""
from __future__ import annotations

from .common import bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

API = "https://api.notion.com/v1"


def _headers(token: str) -> dict:
    return bearer(token, {"Notion-Version": "2022-06-28", "Content-Type": "application/json"})


def _title(item: dict) -> str:
    props = item.get("properties") or {}
    for value in props.values():
        if value.get("type") == "title":
            parts = value.get("title") or []
            return "".join(p.get("plain_text") or "" for p in parts)
    title = item.get("title")
    if isinstance(title, list):
        return "".join(p.get("plain_text") or "" for p in title)
    return str(item.get("id"))


def fetch_notion_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    headers = _headers(token)
    records: list[dict] = []
    start = None
    for _ in range(MAX_PAGES):
        payload = {"page_size": 100}
        if start:
            payload["start_cursor"] = start
        body = request_json("POST", f"{API}/search", headers=headers, json=payload)
        for item in body.get("results") or []:
            kind = "database" if item.get("object") == "database" else "page"
            records.append(record(kind, item.get("id"), {
                "title": _title(item),
                "url": item.get("url"),
                "last_edited": item.get("last_edited_time"),
                "archived": item.get("archived"),
                "parent": item.get("parent"),
            }))
            if kind == "database":
                db_cursor = None
                for _inner in range(MAX_PAGES):
                    query = {"page_size": 100}
                    if db_cursor:
                        query["start_cursor"] = db_cursor
                    rows = request_json("POST", f"{API}/databases/{item.get('id')}/query", headers=headers, json=query)
                    for row in rows.get("results") or []:
                        records.append(record("database_row", row.get("id"), {
                            "database_id": item.get("id"),
                            "title": _title(row),
                            "last_edited": row.get("last_edited_time"),
                            "url": row.get("url"),
                        }))
                    if not rows.get("has_more"):
                        break
                    db_cursor = rows.get("next_cursor")
        if not body.get("has_more"):
            break
        start = body.get("next_cursor")
    return records, next_cursor("notion", cursor, objects=len(records))
