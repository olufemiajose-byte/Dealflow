"""Pipedream Connect HTTP client. Honest not_configured when host keys are unset."""
from __future__ import annotations

import base64
import os
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException

TOKEN_URL = "https://api.pipedream.com/v1/oauth/token"
API = "https://api.pipedream.com/v1"


def pipedream_configured() -> bool:
    return bool(
        os.environ.get("PIPEDREAM_CLIENT_ID")
        and os.environ.get("PIPEDREAM_CLIENT_SECRET")
        and os.environ.get("PIPEDREAM_PROJECT_ID")
    )


def missing_pipedream_env() -> list[str]:
    return [name for name in ("PIPEDREAM_CLIENT_ID", "PIPEDREAM_CLIENT_SECRET", "PIPEDREAM_PROJECT_ID") if not os.environ.get(name)]


def _environment() -> str:
    return os.environ.get("PIPEDREAM_ENVIRONMENT") or "production"


def access_token() -> str:
    if not pipedream_configured() and not (os.environ.get("PIPEDREAM_CLIENT_ID") and os.environ.get("PIPEDREAM_CLIENT_SECRET")):
        raise HTTPException(400, "Pipedream Connect is not configured on this host.")
    with httpx.Client(timeout=15.0) as client:
        res = client.post(TOKEN_URL, json={
            "grant_type": "client_credentials",
            "client_id": os.environ["PIPEDREAM_CLIENT_ID"],
            "client_secret": os.environ["PIPEDREAM_CLIENT_SECRET"],
        })
    if res.status_code >= 400:
        raise HTTPException(502, f"Pipedream token request failed ({res.status_code}).")
    token = (res.json() or {}).get("access_token")
    if not token:
        raise HTTPException(502, "Pipedream did not return an access token.")
    return token


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {access_token()}",
        "X-PD-Environment": _environment(),
        "Content-Type": "application/json",
    }


def create_connect_session(external_user_id: str, provider: str, success_redirect: str, error_redirect: str | None = None) -> dict:
    if not (os.environ.get("PIPEDREAM_CLIENT_ID") and os.environ.get("PIPEDREAM_CLIENT_SECRET")):
        return {
            "ok": False,
            "status": "not_configured",
            "missing_env": missing_pipedream_env() or ["PIPEDREAM_CLIENT_ID", "PIPEDREAM_CLIENT_SECRET"],
            "message": "Pipedream Connect is not configured on this host. DealFlow will not simulate a successful connection.",
        }
    project_id = os.environ.get("PIPEDREAM_PROJECT_ID")
    if not project_id:
        return {
            "ok": False,
            "status": "not_configured",
            "missing_env": ["PIPEDREAM_PROJECT_ID"],
            "message": "Pipedream Connect requires PIPEDREAM_PROJECT_ID. DealFlow will not simulate a successful connection.",
        }
    with httpx.Client(timeout=15.0) as client:
        res = client.post(
            f"{API}/connect/{project_id}/tokens",
            headers=_headers(),
            json={
                "external_user_id": external_user_id,
                "success_redirect_uri": success_redirect,
                "error_redirect_uri": error_redirect or success_redirect,
                "expires_in": 3600,
            },
        )
    if res.status_code >= 400:
        raise HTTPException(502, f"Pipedream connect token failed ({res.status_code}).")
    body = res.json()
    token = body.get("token")
    link = body.get("connect_link_url") or ""
    if token and "token=" not in link:
        link = "https://pipedream.com/_static/connect.html?" + urlencode({
            "token": token,
            "connectLink": "true",
            "app": provider,
        })
    elif link and "app=" not in link:
        sep = "&" if "?" in link else "?"
        link = f"{link}{sep}app={provider}"
    return {
        "ok": True,
        "adapter": "pipedream",
        "authorize_url": link,
        "connect_token": token,
        "expires_at": body.get("expires_at"),
        "provider": provider,
    }


def list_connected_accounts(external_user_id: str, provider: str | None = None) -> list[dict]:
    if not pipedream_configured():
        raise HTTPException(400, "Pipedream Connect is not configured on this host.")
    project_id = os.environ["PIPEDREAM_PROJECT_ID"]
    params = {}
    if provider:
        params["app"] = provider
    with httpx.Client(timeout=15.0) as client:
        res = client.get(
            f"{API}/connect/{project_id}/users/{external_user_id}/accounts",
            headers=_headers(),
            params=params,
        )
    if res.status_code >= 400:
        raise HTTPException(502, f"Pipedream account listing failed ({res.status_code}).")
    body = res.json()
    if isinstance(body, list):
        return body
    return body.get("data") or body.get("accounts") or []


def proxy_fetch(external_user_id: str, account_id: str, url: str, method: str = "GET", payload: dict | None = None) -> Any:
    if not pipedream_configured():
        raise HTTPException(400, "Pipedream Connect is not configured on this host.")
    project_id = os.environ["PIPEDREAM_PROJECT_ID"]
    encoded = base64.urlsafe_b64encode(url.encode("utf-8")).decode("ascii").rstrip("=")
    with httpx.Client(timeout=20.0) as client:
        res = client.request(
            method,
            f"{API}/connect/{project_id}/proxy/{encoded}",
            headers=_headers(),
            params={"external_user_id": external_user_id, "account_id": account_id},
            json=payload,
        )
    if res.status_code >= 400:
        raise HTTPException(502, f"Pipedream proxy fetch failed ({res.status_code}).")
    try:
        return res.json()
    except Exception:
        return {"raw": res.text[:2000]}
