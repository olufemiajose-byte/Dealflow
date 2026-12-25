"""Shared helpers for native provider adapters. Never invents records."""
from __future__ import annotations

from typing import Any


def token_of(creds: dict | None) -> str:
    creds = creds or {}
    return str(creds.get("access_token") or creds.get("api_key") or creds.get("token") or "")


def bearer(token: str, extra: dict | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if extra:
        headers.update(extra)
    return headers


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def record(record_type: str, external_id: Any, payload: dict) -> dict:
    return {
        "record_type": record_type,
        "external_id": str(external_id),
        "payload": payload,
    }


def next_cursor(provider: str, previous: dict | None, **fields: Any) -> dict:
    out = dict(previous or {})
    out["provider"] = provider
    for key, value in fields.items():
        if value is not None:
            out[key] = value
    return out
