"""Composio HTTP client. Honest not_configured when COMPOSIO_API_KEY is unset."""
from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import HTTPException

API = os.environ.get("COMPOSIO_API_BASE", "https://backend.composio.dev/api/v3")


def composio_configured() -> bool:
    return bool(os.environ.get("COMPOSIO_API_KEY"))


def missing_composio_env() -> list[str]:
    return [] if composio_configured() else ["COMPOSIO_API_KEY"]


def _headers() -> dict:
    return {"x-api-key": os.environ["COMPOSIO_API_KEY"], "Content-Type": "application/json"}


def create_connect_session(user_id: str, provider: str, callback_url: str, auth_config_id: str | None = None) -> dict:
    if not composio_configured():
        return {
            "ok": False,
            "status": "not_configured",
            "missing_env": missing_composio_env(),
            "message": "Composio is not configured on this host. DealFlow will not simulate a successful connection.",
        }
    payload: dict[str, Any] = {
        "user_id": user_id,
        "callback_url": callback_url,
    }
    config_id = auth_config_id or os.environ.get(f"COMPOSIO_AUTH_CONFIG_{provider.upper()}") or os.environ.get("COMPOSIO_AUTH_CONFIG_ID")
    if config_id:
        payload["auth_config_id"] = config_id
    else:
        payload["toolkit"] = {"slug": provider}
    with httpx.Client(timeout=15.0) as client:
        res = client.post(f"{API}/connected_accounts/link", headers=_headers(), json=payload)
        if res.status_code >= 400:
            # Fall back to the connected_accounts create endpoint for custom auth configs.
            res = client.post(
                f"{API}/connected_accounts",
                headers=_headers(),
                json={
                    "auth_config": {"id": config_id} if config_id else {"toolkit": provider},
                    "connection": {"user_id": user_id, "callback_url": callback_url},
                },
            )
    if res.status_code >= 400:
        raise HTTPException(502, f"Composio connect session failed ({res.status_code}).")
    body = res.json()
    redirect = body.get("redirect_url") or body.get("redirect_uri") or ((body.get("connectionData") or {}).get("val") or {}).get("redirectUrl")
    if not redirect:
        raise HTTPException(502, "Composio did not return a connect URL.")
    return {
        "ok": True,
        "adapter": "composio",
        "authorize_url": redirect,
        "connected_account_id": body.get("connected_account_id") or body.get("id"),
        "link_token": body.get("link_token"),
        "provider": provider,
    }


def list_connected_accounts(user_id: str | None = None, provider: str | None = None) -> list[dict]:
    if not composio_configured():
        raise HTTPException(400, "Composio is not configured on this host.")
    params: dict[str, Any] = {"limit": 100}
    if user_id:
        params["user_ids"] = user_id
    if provider:
        params["toolkit_slugs"] = provider
    with httpx.Client(timeout=15.0) as client:
        res = client.get(f"{API}/connected_accounts", headers=_headers(), params=params)
    if res.status_code >= 400:
        raise HTTPException(502, f"Composio account listing failed ({res.status_code}).")
    body = res.json()
    return body.get("items") or body.get("data") or body.get("connected_accounts") or []


def proxy_fetch(connected_account_id: str, endpoint: str, method: str = "GET", body: dict | None = None) -> Any:
    if not composio_configured():
        raise HTTPException(400, "Composio is not configured on this host.")
    with httpx.Client(timeout=20.0) as client:
        res = client.post(
            f"{API}/tools/execute/proxy",
            headers=_headers(),
            json={
                "connected_account_id": connected_account_id,
                "endpoint": endpoint,
                "method": method,
                "body": body,
            },
        )
    if res.status_code >= 400:
        raise HTTPException(502, f"Composio proxy fetch failed ({res.status_code}).")
    payload = res.json()
    return payload.get("data") if isinstance(payload, dict) and "data" in payload else payload
