"""Multi-tenant connector engine: OAuth, API keys, sync, revoke. Never simulates auth."""
from __future__ import annotations

import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException

from ..config import get_settings
from ..db import execute, jsonb, q, q1
from .audit import record
from .connector_catalog import CATALOG, OAUTH_AUTHORIZE, OAUTH_TOKEN, catalog_item
from .crypto import decrypt_secret, encrypt_secret
from .metrics import recompute_metrics

VERIFY_TIMEOUT = 8.0


def _base_url() -> str:
    s = get_settings()
    return (s.app_base_url or os.environ.get("APP_BASE_URL") or "http://127.0.0.1:8000").rstrip("/")


def callback_url(provider: str) -> str:
    return f"{_base_url()}/api/connections/{provider}/oauth/callback"


def _env_ready(item: dict) -> tuple[bool, list[str]]:
    missing = [name for name in item.get("oauth_env") or [] if not os.environ.get(name)]
    adapter_ready = bool(
        (os.environ.get("PIPEDREAM_CLIENT_ID") and os.environ.get("PIPEDREAM_CLIENT_SECRET"))
        or os.environ.get("COMPOSIO_API_KEY")
    )
    if missing and adapter_ready:
        return True, []
    return (not missing, missing)


def ensure_catalog(org_id: str) -> None:
    for item in CATALOG:
        q1(
            """
            insert into connections (org_id, provider, display_name, category, status, data_mode, capabilities, permissions, health)
            values (%s, %s, %s, %s, 'not_connected', 'none', %s, %s, 'unknown')
            on conflict (org_id, provider) do update set
              display_name = excluded.display_name,
              category = excluded.category,
              capabilities = excluded.capabilities
            returning id
            """,
            (
                org_id, item["provider"], item["display_name"], item["category"],
                jsonb(item["capabilities"]),
                jsonb({"read": True, "write": "write" in item["capabilities"], "monitor": "monitor" in item["capabilities"]}),
            ),
        )


def list_engine_connections(org_id: str) -> list[dict]:
    ensure_catalog(org_id)
    allowed = {c["provider"] for c in CATALOG}
    rows = q("select * from connections where org_id = %s order by category, display_name", (org_id,))
    out = []
    for row in rows:
        if row["provider"] not in allowed:
            continue
        item = catalog_item(row["provider"]) or {}
        ready, missing = _env_ready(item) if "oauth" in (item.get("auth") or []) else (True, [])
        cred = q1(
            "select id, credential_kind, expires_at, updated_at from connection_credentials where org_id = %s and provider = %s",
            (org_id, row["provider"]),
        )
        from .providers.capabilities import provider_capability
        cap = provider_capability(row["provider"])
        out.append({
            **dict(row),
            "auth_modes": item.get("auth") or [],
            "oauth_ready": ready,
            "missing_env": missing,
            "capability": cap,
            "sync_mode": cap["sync_mode"],
            "callback_url": callback_url(row["provider"]),
            "adapter": {
                "pipedream": bool(os.environ.get("PIPEDREAM_CLIENT_ID") and os.environ.get("PIPEDREAM_CLIENT_SECRET")),
                "composio": bool(os.environ.get("COMPOSIO_API_KEY")),
            },
            "has_credentials": bool(cred),
            "credential_kind": cred["credential_kind"] if cred else None,
            "webhook_url": f"{_base_url()}/api/connections/{row['provider']}/webhook",
            "detail": _detail(row, item, missing),
        })
    return out


def _detail(row: dict, item: dict, missing: list[str]) -> str:
    if row["status"] == "connected":
        return f"Authorized {row.get('credential_kind') or 'connection'}. Last sync: {row.get('last_synced_at') or row.get('last_sync_at') or 'never'}."
    if missing:
        return "OAuth host credentials are not configured. Required: " + ", ".join(missing)
    if "api_key" in (item.get("auth") or []):
        return "Not connected. Paste a live API key to verify against the provider."
    return "Not connected. Launch OAuth to authorize this workspace."


def connection_detail(org_id: str, provider: str) -> dict:
    rows = [c for c in list_engine_connections(org_id) if c["provider"] == provider]
    if not rows:
        raise HTTPException(404, "Unknown provider")
    row = rows[0]
    secret = None
    if row.get("webhook_secret_encrypted"):
        secret = decrypt_secret(row["webhook_secret_encrypted"])
    else:
        secret = secrets.token_urlsafe(24)
        execute(
            "update connections set webhook_secret_encrypted = %s where org_id = %s and provider = %s",
            (encrypt_secret(secret), org_id, provider),
        )
    row["webhook_secret"] = secret
    return row


def _store_credentials(org_id: str, user_id: str, provider: str, kind: str, payload: dict, expires_at=None) -> dict:
    ensure_catalog(org_id)
    conn = q1("select * from connections where org_id = %s and provider = %s", (org_id, provider))
    cipher = encrypt_secret(json.dumps(payload))
    q1(
        """
        insert into connection_credentials (org_id, user_id, connection_id, provider, credential_kind, ciphertext, expires_at)
        values (%s, %s, %s, %s, %s, %s, %s)
        on conflict (org_id, provider) do update set
          user_id = excluded.user_id,
          credential_kind = excluded.credential_kind,
          ciphertext = excluded.ciphertext,
          expires_at = excluded.expires_at,
          updated_at = now()
        returning id
        """,
        (org_id, user_id, conn["id"], provider, kind, cipher, expires_at),
    )
    execute(
        """
        update connections set status = 'connected', data_mode = 'live', health = 'healthy',
          authorized_user_id = %s, last_error = null, last_sync_at = now()
        where org_id = %s and provider = %s
        """,
        (user_id, org_id, provider),
    )
    record(org_id, user_id, "connection.authorized", {"provider": provider, "kind": kind})
    return connection_detail(org_id, provider)


def load_credentials(org_id: str, provider: str) -> dict | None:
    row = q1(
        "select ciphertext from connection_credentials where org_id = %s and provider = %s",
        (org_id, provider),
    )
    if not row:
        return None
    return json.loads(decrypt_secret(row["ciphertext"]))


def verify_api_key(provider: str, api_key: str, extra: dict | None = None) -> dict:
    extra = extra or {}
    headers = {"Authorization": f"Bearer {api_key}"}
    url = None
    auth = None
    if provider == "stripe":
        url = "https://api.stripe.com/v1/account"
        auth = (api_key, "")
        headers = {}
    elif provider == "close":
        url = "https://api.close.com/api/v1/me/"
        auth = (api_key, "")
        headers = {}
    elif provider == "hubspot":
        url = "https://api.hubapi.com/crm/v3/objects/contacts?limit=1"
    elif provider == "gohighlevel":
        url = "https://services.leadconnectorhq.com/users/"
        headers = {"Authorization": f"Bearer {api_key}", "Version": "2021-07-28"}
    elif provider == "posthog":
        host = (extra.get("host") or "https://app.posthog.com").rstrip("/")
        url = f"{host}/api/projects/"
    elif provider == "slack":
        url = "https://slack.com/api/auth.test"
    elif provider == "whop":
        url = "https://api.whop.com/api/v5/company"
    elif provider == "twilio":
        sid = extra.get("account_sid") or ""
        if not sid:
            raise HTTPException(422, "Twilio verification requires account_sid and auth token.")
        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}.json"
        auth = (sid, api_key)
        headers = {}
    else:
        raise HTTPException(422, f"{provider} does not accept a direct API key.")
    try:
        with httpx.Client(timeout=VERIFY_TIMEOUT) as client:
            res = client.get(url, headers=headers, auth=auth)
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Provider verification failed: {exc.__class__.__name__}") from exc
    if res.status_code >= 400:
        raise HTTPException(401, f"Provider rejected the credential ({res.status_code}).")
    body: Any
    try:
        body = res.json()
    except Exception:
        body = {"raw": res.text[:300]}
    if provider == "slack" and isinstance(body, dict) and body.get("ok") is False:
        raise HTTPException(401, body.get("error") or "Slack rejected the token.")
    return {"ok": True, "status_code": res.status_code, "account": _safe_account(provider, body)}


def _safe_account(provider: str, body: Any) -> dict:
    if not isinstance(body, dict):
        return {"provider": provider}
    keys = ("id", "email", "name", "business_name", "account_id", "team", "user", "company")
    return {k: body.get(k) for k in keys if k in body}


def connect_api_key(org_id: str, user_id: str, provider: str, api_key: str, extra: dict | None = None) -> dict:
    item = catalog_item(provider)
    if not item or "api_key" not in item.get("auth", []):
        raise HTTPException(422, "This provider does not support direct API key connection.")
    if not api_key or len(api_key.strip()) < 8:
        raise HTTPException(422, "A live API key is required.")
    verified = verify_api_key(provider, api_key.strip(), extra)
    stored = _store_credentials(org_id, user_id, provider, "api_key", {"api_key": api_key.strip(), **(extra or {})})
    stored["verification"] = verified
    if provider == "twilio":
        phone = (extra or {}).get("from_number") or (extra or {}).get("phone")
        msid = (extra or {}).get("messaging_service_sid")
        if phone or msid:
            execute(
                """
                insert into org_telephony (org_id, phone_e164, messaging_service_sid, updated_at)
                values (%s, %s, %s, now())
                on conflict (org_id) do update set
                  phone_e164 = coalesce(excluded.phone_e164, org_telephony.phone_e164),
                  messaging_service_sid = coalesce(excluded.messaging_service_sid, org_telephony.messaging_service_sid),
                  updated_at = now()
                """,
                (org_id, phone, msid),
            )
    return stored


def adapter_status() -> dict:
    return {
        "pipedream_configured": bool(os.environ.get("PIPEDREAM_CLIENT_ID") and os.environ.get("PIPEDREAM_CLIENT_SECRET")),
        "composio_configured": bool(os.environ.get("COMPOSIO_API_KEY")),
        "pipedream_missing": [name for name in ("PIPEDREAM_CLIENT_ID", "PIPEDREAM_CLIENT_SECRET") if not os.environ.get(name)],
        "composio_missing": [] if os.environ.get("COMPOSIO_API_KEY") else ["COMPOSIO_API_KEY"],
    }


def adapter_start(org_id: str, user_id: str, provider: str, adapter: str) -> dict:
    item = catalog_item(provider)
    if not item:
        raise HTTPException(404, "Unknown provider")
    adapter = (adapter or "").strip().lower()
    if adapter not in {"pipedream", "composio"}:
        raise HTTPException(422, "Adapter must be pipedream or composio.")
    status = adapter_status()
    redirect = callback_url(provider)
    if adapter == "pipedream" and not status["pipedream_configured"]:
        return {
            "ok": False,
            "simulated": False,
            "adapter": "pipedream",
            "provider": provider,
            "missing_env": status["pipedream_missing"],
            "callback_url": redirect,
            "message": "Pipedream Connect is not configured on this host. DealFlow will not simulate a successful connection.",
        }
    if adapter == "composio" and not status["composio_configured"]:
        return {
            "ok": False,
            "simulated": False,
            "adapter": "composio",
            "provider": provider,
            "missing_env": status["composio_missing"],
            "callback_url": redirect,
            "message": "Composio is not configured on this host. DealFlow will not simulate a successful connection.",
        }
    state = secrets.token_urlsafe(24)
    execute(
        """
        insert into oauth_states (state, org_id, user_id, provider, redirect_uri, expires_at)
        values (%s, %s, %s, %s, %s, %s)
        """,
        (state, org_id, user_id, provider, redirect, datetime.now(timezone.utc) + timedelta(minutes=15)),
    )
    if adapter == "pipedream":
        url = (
            "https://pipedream.com/_static/connect.html?"
            + urlencode({
                "app": provider,
                "oauthAppId": os.environ.get("PIPEDREAM_CLIENT_ID", ""),
                "state": state,
                "redirect_uri": redirect,
            })
        )
    else:
        url = (
            "https://backend.composio.dev/api/v1/connectedAccounts?"
            + urlencode({"provider": provider, "state": state, "redirect_uri": redirect})
        )
    return {
        "ok": True,
        "simulated": False,
        "adapter": adapter,
        "authorize_url": url,
        "state": state,
        "callback_url": redirect,
    }


def oauth_start(org_id: str, user_id: str, provider: str, adapter: str | None = None) -> dict:
    if adapter:
        return adapter_start(org_id, user_id, provider, adapter)
    item = catalog_item(provider)
    if not item or "oauth" not in item.get("auth", []):
        raise HTTPException(422, "This provider does not support OAuth.")
    ready, missing = _env_ready(item)
    redirect = callback_url(provider)
    native_ready = not any(not os.environ.get(name) for name in (item.get("oauth_env") or []))
    if not native_ready:
        adapters = adapter_status()
        return {
            "ok": False,
            "simulated": False,
            "provider": provider,
            "missing_env": missing or list(item.get("oauth_env") or []),
            "callback_url": redirect,
            "adapter": adapters,
            "message": "OAuth is not configured on this host. Set the required environment variables. DealFlow will not simulate a successful connection.",
        }
    state = secrets.token_urlsafe(24)
    execute(
        """
        insert into oauth_states (state, org_id, user_id, provider, redirect_uri, expires_at)
        values (%s, %s, %s, %s, %s, %s)
        """,
        (state, org_id, user_id, provider, redirect, datetime.now(timezone.utc) + timedelta(minutes=15)),
    )
    client_id = os.environ.get((item.get("oauth_env") or ["CLIENT_ID"])[0], "")
    params = {
        "client_id": client_id,
        "redirect_uri": redirect,
        "response_type": "code",
        "state": state,
    }
    if provider.startswith("google") or provider in {"gmail", "ga4"}:
        params["access_type"] = "offline"
        params["prompt"] = "consent"
        if provider == "gmail":
            from .providers.gmail import gmail_scopes
            params["scope"] = gmail_scopes()
        elif provider == "ga4":
            params["scope"] = "openid email profile https://www.googleapis.com/auth/analytics.readonly"
        elif provider == "google_calendar":
            params["scope"] = "openid email profile https://www.googleapis.com/auth/calendar.readonly"
        elif provider == "google_drive":
            params["scope"] = "openid email profile https://www.googleapis.com/auth/drive.readonly"
        elif provider == "google_ads":
            params["scope"] = "openid email profile https://www.googleapis.com/auth/adwords"
        else:
            params["scope"] = "openid email profile"
    if provider == "hubspot":
        params["scope"] = "crm.objects.contacts.read crm.objects.deals.read crm.objects.owners.read crm.schemas.deals.read sales-email-read"
    if provider == "quickbooks":
        params["scope"] = "com.intuit.quickbooks.accounting"
    url = f"{OAUTH_AUTHORIZE[provider]}?{urlencode(params)}"
    if os.environ.get("COMPOSIO_API_KEY") and not client_id:
        url = f"https://backend.composio.dev/api/v1/connectedAccounts?provider={provider}&state={state}"
    return {"ok": True, "authorize_url": url, "state": state, "callback_url": redirect, "simulated": False}


def oauth_callback(provider: str, code: str | None, state: str | None, error: str | None = None, extra: dict | None = None) -> dict:
    if error:
        raise HTTPException(400, f"OAuth was not completed: {error}")
    if not code or not state:
        raise HTTPException(400, "OAuth callback is missing code or state.")
    row = q1("select * from oauth_states where state = %s and provider = %s", (state, provider))
    if not row:
        raise HTTPException(400, "OAuth state is invalid or expired.")
    if row["expires_at"] < datetime.now(timezone.utc):
        raise HTTPException(400, "OAuth state expired.")
    item = catalog_item(provider) or {}
    client_id = os.environ.get((item.get("oauth_env") or ["CLIENT_ID"])[0], "")
    client_secret = os.environ.get((item.get("oauth_env") or ["", "CLIENT_SECRET"])[1], "")
    token_url = OAUTH_TOKEN.get(provider)
    if not token_url or not client_id or not client_secret:
        raise HTTPException(400, "OAuth host credentials are not configured. Token exchange was not attempted.")
    try:
        with httpx.Client(timeout=VERIFY_TIMEOUT) as client:
            res = client.post(token_url, data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": row["redirect_uri"],
                "client_id": client_id,
                "client_secret": client_secret,
            })
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Token exchange failed: {exc.__class__.__name__}") from exc
    if res.status_code >= 400:
        raise HTTPException(401, f"Provider rejected the OAuth code ({res.status_code}).")
    payload = res.json()
    if extra:
        payload.update({k: v for k, v in extra.items() if v})
        if extra.get("realmId") and not payload.get("realm_id"):
            payload["realm_id"] = extra["realmId"]
    if not payload.get("access_token"):
        raise HTTPException(401, "Provider did not return an access token.")
    expires = None
    if payload.get("expires_in"):
        expires = datetime.now(timezone.utc) + timedelta(seconds=int(payload["expires_in"]))
    stored = _store_credentials(str(row["org_id"]), str(row["user_id"]), provider, "oauth", payload, expires)
    execute("delete from oauth_states where state = %s", (state,))
    return stored


def refresh_oauth(org_id: str, provider: str) -> dict:
    creds = load_credentials(org_id, provider)
    if not creds or not creds.get("refresh_token"):
        raise HTTPException(409, "No refresh token is stored for this connection.")
    item = catalog_item(provider) or {}
    client_id = os.environ.get((item.get("oauth_env") or ["CLIENT_ID"])[0], "")
    client_secret = os.environ.get((item.get("oauth_env") or ["", "CLIENT_SECRET"])[1], "")
    token_url = OAUTH_TOKEN.get(provider)
    if not token_url or not client_id:
        raise HTTPException(400, "OAuth host credentials are not configured.")
    with httpx.Client(timeout=VERIFY_TIMEOUT) as client:
        res = client.post(token_url, data={
            "grant_type": "refresh_token",
            "refresh_token": creds["refresh_token"],
            "client_id": client_id,
            "client_secret": client_secret,
        })
    if res.status_code >= 400:
        execute(
            "update connections set health = 'degraded', last_error = %s where org_id = %s and provider = %s",
            (f"Refresh failed ({res.status_code})", org_id, provider),
        )
        raise HTTPException(401, "Token refresh failed.")
    payload = {**creds, **res.json()}
    user = q1("select authorized_user_id from connections where org_id = %s and provider = %s", (org_id, provider))
    return _store_credentials(org_id, str(user["authorized_user_id"]), provider, "oauth", payload)


def disconnect(org_id: str, user_id: str, provider: str) -> dict:
    execute("delete from connection_credentials where org_id = %s and provider = %s", (org_id, provider))
    execute(
        """
        update connections set status = 'not_connected', data_mode = 'none', health = 'unknown',
          authorized_user_id = null, last_error = null, synced_record_count = 0
        where org_id = %s and provider = %s
        """,
        (org_id, provider),
    )
    record(org_id, user_id, "connection.revoked", {"provider": provider})
    return connection_detail(org_id, provider)


def update_permissions(org_id: str, provider: str, permissions: dict) -> dict:
    execute(
        "update connections set permissions = %s where org_id = %s and provider = %s",
        (jsonb({
            "read": bool(permissions.get("read", True)),
            "write": bool(permissions.get("write", False)),
            "monitor": bool(permissions.get("monitor", False)),
        }), org_id, provider),
    )
    return connection_detail(org_id, provider)


def _upsert_record(org_id: str, connection_id: str | None, provider: str, record_type: str, external_id: str, payload: dict, provenance: dict) -> bool:
    key = f"{provider}:{record_type}:{external_id}"
    existing = q1("select id from source_records where org_id = %s and idempotency_key = %s", (org_id, key))
    if existing:
        execute(
            "update source_records set payload = %s, provenance = %s, observed_at = now() where id = %s",
            (jsonb(payload), jsonb(provenance), existing["id"]),
        )
        return False
    q1(
        """
        insert into source_records (org_id, connection_id, provider, record_type, external_id, idempotency_key, payload, provenance)
        values (%s, %s, %s, %s, %s, %s, %s, %s) returning id
        """,
        (org_id, connection_id, provider, record_type, external_id, key, jsonb(payload), jsonb(provenance)),
    )
    return True


def _maybe_refresh(org_id: str, provider: str, creds: dict) -> dict:
    row = q1(
        "select expires_at, credential_kind from connection_credentials where org_id = %s and provider = %s",
        (org_id, provider),
    )
    if not row or row.get("credential_kind") != "oauth":
        return creds
    expires = row.get("expires_at")
    if expires is None:
        return creds
    now = datetime.now(timezone.utc)
    exp = expires if getattr(expires, "tzinfo", None) else expires.replace(tzinfo=timezone.utc)
    if exp - now > timedelta(minutes=5):
        return creds
    if not creds.get("refresh_token"):
        return creds
    refresh_oauth(org_id, provider)
    return load_credentials(org_id, provider) or creds


def sync_connection(org_id: str, user_id: str, provider: str) -> dict:
    conn = q1("select * from connections where org_id = %s and provider = %s", (org_id, provider))
    if not conn or conn["status"] != "connected":
        raise HTTPException(409, "Connect and verify this provider before syncing.")
    creds = _maybe_refresh(org_id, provider, load_credentials(org_id, provider) or {})
    inserted = 0
    fetched = 0
    error = None
    cursor = conn.get("sync_cursor") or {}
    next_cursor = cursor
    try:
        records, next_cursor = _fetch_provider_records(provider, creds, cursor)
        fetched = len(records)
        for rec in records:
            if _upsert_record(
                org_id, str(conn["id"]), provider, rec["record_type"], rec["external_id"],
                rec["payload"], {"provider": provider, "synced_by": user_id, "mode": "live"},
            ):
                inserted += 1
    except HTTPException:
        raise
    except Exception as exc:
        error = str(exc)
        execute(
            "update connections set health = 'degraded', last_error = %s where id = %s",
            (error, conn["id"]),
        )
        raise HTTPException(502, f"Sync failed: {error}") from exc
    count = q1("select count(*) as n from source_records where org_id = %s and provider = %s", (org_id, provider))
    from .providers.capabilities import provider_capability
    cap = provider_capability(provider)
    honest_note = None
    if fetched == 0:
        honest_note = (
            "Sync completed and returned no records. DealFlow will not claim this provider synced data."
            if cap["sync_mode"] != "none"
            else "Deep sync is not implemented for this provider. Authentication is stored. CSV import remains available."
        )
    execute(
        """
        update connections set last_synced_at = now(), last_sync_at = now(), synced_record_count = %s,
          health = 'healthy', last_error = %s, sync_cursor = %s
        where id = %s
        """,
        (int(count["n"]), honest_note, jsonb(next_cursor or {}), conn["id"]),
    )
    recompute_metrics(org_id)
    record(org_id, user_id, "connection.synced", {"provider": provider, "inserted": inserted, "fetched": fetched})
    return {
        "provider": provider,
        "fetched": fetched,
        "inserted": inserted,
        "synced_record_count": int(count["n"]),
        "deep_sync": cap["deep_sync"],
        "note": honest_note,
    }


def _fetch_provider_records(provider: str, creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    from .providers.gmail import fetch_gmail_records
    from .providers.hubspot import fetch_hubspot_records
    from .providers.quickbooks import fetch_quickbooks_records
    from .providers.stripe import fetch_stripe_records

    if provider == "stripe":
        return fetch_stripe_records(creds, cursor)
    if provider == "hubspot":
        return fetch_hubspot_records(creds, cursor)
    if provider == "quickbooks":
        return fetch_quickbooks_records(creds, cursor)
    if provider == "gmail":
        return fetch_gmail_records(creds, cursor)

    api_key = creds.get("api_key") or creds.get("access_token")
    if not api_key:
        return [], cursor or {}
    headers = {"Authorization": f"Bearer {api_key}"}
    url = None
    auth = None
    if provider == "close":
        url = "https://api.close.com/api/v1/lead/?_limit=20"
        auth = (api_key, "")
        headers = {}
    elif provider == "posthog":
        url = "https://app.posthog.com/api/projects/"
    else:
        return [], cursor or {}
    last_error = None
    for attempt in range(3):
        try:
            with httpx.Client(timeout=VERIFY_TIMEOUT) as client:
                res = client.get(url, headers=headers, auth=auth)
            if res.status_code == 429:
                last_error = "rate_limited"
                continue
            if res.status_code >= 400:
                raise HTTPException(502, f"Provider sync returned {res.status_code}")
            body = res.json()
            return _normalize_sync(provider, body), cursor or {}
        except httpx.HTTPError as exc:
            last_error = exc.__class__.__name__
    raise HTTPException(502, f"Provider sync failed after retries: {last_error}")


def _normalize_sync(provider: str, body: Any) -> list[dict]:
    rows = []
    if provider == "stripe":
        for item in (body.get("data") or [])[:50]:
            rows.append({
                "record_type": "charge",
                "external_id": str(item.get("id")),
                "payload": {"amount": (item.get("amount") or 0) / 100, "status": item.get("status"), "created": item.get("created")},
            })
    elif provider == "hubspot":
        for item in (body.get("results") or [])[:50]:
            rows.append({
                "record_type": "contact",
                "external_id": str(item.get("id")),
                "payload": item.get("properties") or {},
            })
    elif provider == "close":
        for item in (body.get("data") or [])[:50]:
            rows.append({
                "record_type": "lead",
                "external_id": str(item.get("id")),
                "payload": {"name": item.get("display_name"), "status": item.get("status_label")},
            })
    elif provider == "posthog":
        for item in (body.get("results") or body if isinstance(body, list) else [])[:20]:
            if isinstance(item, dict):
                rows.append({
                    "record_type": "project",
                    "external_id": str(item.get("id") or item.get("uuid")),
                    "payload": {"name": item.get("name")},
                })
    return rows
