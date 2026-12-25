"""Signed inbound connection webhooks. Unsigned POSTs are rejected."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging

from fastapi import HTTPException, Request

from ..db import execute, jsonb, q, q1
from .connector_engine import _upsert_record
from .crypto import decrypt_secret
from .metrics import recompute_metrics
from .proactivity import evaluate_triggers

log = logging.getLogger("dealflow.connection_webhooks")


def _hmac_hex(secret: str, payload: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def _signatures_match(secret: str, payload: bytes, provided: str) -> bool:
    if not secret or not provided:
        return False
    expected = _hmac_hex(secret, payload)
    candidates = {provided.strip(), provided.strip().removeprefix("sha256=")}
    return any(hmac.compare_digest(expected, item) for item in candidates if item)


def _connection_secrets(provider: str) -> list[dict]:
    rows = q(
        """
        select c.id, c.org_id, c.provider, c.webhook_secret_encrypted, c.status
        from connections c
        where c.provider = %s and c.webhook_secret_encrypted is not null
        """,
        (provider,),
    )
    out = []
    for row in rows:
        try:
            secret = decrypt_secret(row["webhook_secret_encrypted"])
        except Exception:
            continue
        out.append({**dict(row), "secret": secret})
    return out


def _event_id(provider: str, body: dict, payload: bytes) -> str:
    for key in ("id", "event_id", "eventId", "uuid"):
        if body.get(key):
            return str(body[key])
    return hashlib.sha256(provider.encode() + payload).hexdigest()


async def ingest_connection_webhook(provider: str, request: Request) -> dict:
    payload = await request.body()
    signature = (
        request.headers.get("X-DealFlow-Signature")
        or request.headers.get("X-Hub-Signature-256")
        or request.headers.get("X-HubSpot-Signature")
        or request.headers.get("Stripe-Signature")
        or request.headers.get("X-Webhook-Signature")
        or ""
    )
    shared = request.headers.get("X-DealFlow-Webhook-Secret") or request.headers.get("X-Webhook-Secret") or ""
    if not signature and not shared:
        raise HTTPException(401, "Webhook signature is required.")

    matched = None
    for row in _connection_secrets(provider):
        secret = row["secret"]
        if shared and hmac.compare_digest(secret, shared):
            matched = row
            break
        if signature and _signatures_match(secret, payload, signature.split(",")[0].split("=")[-1] if "v1=" not in signature else signature):
            matched = row
            break
        # Stripe-style header: t=...,v1=...
        if signature and "v1=" in signature:
            parts = dict(item.split("=", 1) for item in signature.split(",") if "=" in item)
            signed = f"{parts.get('t', '')}.".encode() + payload
            expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
            if parts.get("v1") and hmac.compare_digest(expected, parts["v1"]):
                matched = row
                break
    if not matched:
        raise HTTPException(403, "Webhook signature is invalid.")

    try:
        body = json.loads(payload.decode("utf-8") or "{}")
        if not isinstance(body, dict):
            body = {"payload": body}
    except Exception:
        body = {"raw": payload.decode("utf-8", errors="replace")[:4000]}

    org_id = str(matched["org_id"])
    event_id = _event_id(provider, body, payload)
    existing = q1(
        "select id from webhook_receipts where org_id = %s and provider = %s and event_id = %s",
        (org_id, provider, event_id),
    )
    if existing:
        return {"ok": True, "provider": provider, "received": True, "duplicate": True, "org_id": org_id}

    q1(
        """
        insert into webhook_receipts (org_id, provider, event_id, payload)
        values (%s, %s, %s, %s) returning id
        """,
        (org_id, provider, event_id, jsonb(body)),
    )
    record_type = str(body.get("type") or body.get("record_type") or "webhook_event")
    external_id = str(body.get("id") or event_id)
    _upsert_record(
        org_id,
        str(matched["id"]),
        provider,
        record_type,
        external_id,
        body,
        {"provider": provider, "mode": "live", "source": "webhook"},
    )
    execute(
        "update connections set last_synced_at = now(), last_sync_at = now() where id = %s",
        (matched["id"],),
    )
    recompute_metrics(org_id)
    evaluation = evaluate_triggers(org_id, None)
    return {
        "ok": True,
        "provider": provider,
        "received": True,
        "duplicate": False,
        "org_id": org_id,
        "event_id": event_id,
        "triggers": {"stayed_quiet": evaluation.get("stayed_quiet"), "outcome": evaluation.get("outcome")},
    }
