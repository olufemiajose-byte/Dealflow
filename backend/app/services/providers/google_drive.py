"""Google Drive: metadata and document index."""
from __future__ import annotations

from .common import bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

API = "https://www.googleapis.com/drive/v3/files"


def fetch_google_drive_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    headers = bearer(token)
    page_token = None
    records: list[dict] = []
    modified_after = (cursor or {}).get("modified_after")
    max_modified = modified_after
    for _ in range(MAX_PAGES):
        params = {
            "pageSize": 100,
            "fields": "nextPageToken, files(id,name,mimeType,modifiedTime,createdTime,owners,webViewLink,size,trashed,parents)",
            "q": "trashed = false",
        }
        if modified_after:
            params["q"] += f" and modifiedTime > '{modified_after}'"
        if page_token:
            params["pageToken"] = page_token
        body = request_json("GET", API, headers=headers, params=params)
        for item in body.get("files") or []:
            modified = item.get("modifiedTime")
            records.append(record("document", item.get("id"), {
                "name": item.get("name"),
                "mime_type": item.get("mimeType"),
                "modified": modified,
                "created": item.get("createdTime"),
                "owner": ((item.get("owners") or [{}])[0].get("emailAddress")),
                "url": item.get("webViewLink"),
                "size": item.get("size"),
                "parents": item.get("parents"),
            }))
            if modified:
                max_modified = max(str(max_modified or ""), str(modified))
        page_token = body.get("nextPageToken")
        if not page_token:
            break
    return records, next_cursor("google_drive", cursor, modified_after=max_modified)
