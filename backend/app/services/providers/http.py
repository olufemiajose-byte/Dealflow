"""Shared HTTP helpers for paginated provider sync. Never invents records."""
from __future__ import annotations

import time
from typing import Any, Callable

import httpx
from fastapi import HTTPException

TIMEOUT = 20.0
MAX_PAGES = 50


def request_json(
    method: str,
    url: str,
    *,
    headers: dict | None = None,
    auth: tuple | None = None,
    params: dict | None = None,
    data: dict | None = None,
    json: dict | list | None = None,
    retries: int = 3,
) -> Any:
    last_error = None
    for attempt in range(retries):
        try:
            with httpx.Client(timeout=TIMEOUT) as client:
                res = client.request(
                    method, url, headers=headers, auth=auth, params=params, data=data, json=json,
                )
            if res.status_code == 429:
                last_error = "rate_limited"
                time.sleep(0.4 * (attempt + 1))
                continue
            if res.status_code == 401:
                raise HTTPException(401, "Provider rejected the stored credential.")
            if res.status_code >= 400:
                raise HTTPException(502, f"Provider returned {res.status_code}")
            if not res.content:
                return {}
            return res.json()
        except HTTPException:
            raise
        except httpx.HTTPError as exc:
            last_error = exc.__class__.__name__
            time.sleep(0.2 * (attempt + 1))
    raise HTTPException(502, f"Provider request failed after retries: {last_error}")


def paginate_cursor(
    fetch_page: Callable[[str | None], tuple[list[dict], str | None, bool]],
    *,
    max_pages: int = MAX_PAGES,
) -> list[dict]:
    rows: list[dict] = []
    cursor = None
    for _ in range(max_pages):
        page, cursor, done = fetch_page(cursor)
        rows.extend(page)
        if done or not cursor:
            break
    return rows
