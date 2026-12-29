"""Whop webhook signature verification and membership event extraction."""
from __future__ import annotations

import base64
import hashlib
import hmac
import time
from typing import Any, Mapping

PROVISION_EVENTS = {
    "payment.succeeded",
    "membership.went_valid",
    "membership_went_valid",
    "membership.activated",
}

TIMESTAMP_TOLERANCE_SECONDS = 300


def _header(headers: Mapping[str, str], name: str) -> str:
    if name in headers:
        return str(headers.get(name) or "")
    lowered = {str(k).lower(): v for k, v in headers.items()}
    return str(lowered.get(name.lower()) or "")


def _compare(expected: str, provided: str) -> bool:
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)


def verify_standard_webhook(
    secret: str,
    payload: bytes,
    headers: Mapping[str, str],
    *,
    now: float | None = None,
    tolerance: int = TIMESTAMP_TOLERANCE_SECONDS,
) -> bool:
    """Verify Standard Webhooks HMAC-SHA256 (webhook-id / timestamp / signature)."""
    msg_id = _header(headers, "webhook-id")
    timestamp = _header(headers, "webhook-timestamp")
    signature_header = _header(headers, "webhook-signature")
    if not (msg_id and timestamp and signature_header):
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    current = time.time() if now is None else now
    if abs(current - ts) > tolerance:
        return False
    signed = f"{msg_id}.{timestamp}.".encode("utf-8") + payload
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).digest()
    expected_b64 = base64.b64encode(digest).decode("ascii")
    expected_hex = digest.hex()
    for item in signature_header.split():
        value = item.split(",", 1)[-1].strip()
        if _compare(expected_b64, value) or _compare(expected_hex, value):
            return True
    return False


def verify_legacy_whop_signature(secret: str, payload: bytes, header: str) -> bool:
    """Verify x-whop-signature as HMAC-SHA256 of the raw body (hex or base64)."""
    provided = (header or "").strip()
    if not provided:
        return False
    if provided.lower().startswith("sha256="):
        provided = provided.split("=", 1)[1].strip()
    digest = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).digest()
    candidates = {
        digest.hex(),
        base64.b64encode(digest).decode("ascii"),
    }
    return any(_compare(candidate, provided) for candidate in candidates)


def verify_whop_signature(
    secret: str,
    payload: bytes,
    headers: Mapping[str, str],
    *,
    now: float | None = None,
    tolerance: int = TIMESTAMP_TOLERANCE_SECONDS,
) -> bool:
    if verify_standard_webhook(secret, payload, headers, now=now, tolerance=tolerance):
        return True
    return verify_legacy_whop_signature(secret, payload, _header(headers, "x-whop-signature"))


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _first_str(*values: Any) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return str(value)
    return ""


def extract_membership_event(event: dict) -> dict:
    """Pull email, name, plan/membership IDs, and application_id from a Whop event."""
    data = _as_dict(event.get("data") or event)
    user = _as_dict(data.get("user") or data.get("member") or event.get("user"))
    membership = _as_dict(data.get("membership"))
    metadata = _as_dict(data.get("metadata") or membership.get("metadata") or event.get("metadata"))
    email = _first_str(
        data.get("customer_email"),
        data.get("user_email"),
        data.get("email"),
        user.get("email"),
        membership.get("email"),
        _as_dict(data.get("customer")).get("email"),
    ).lower()
    name = _first_str(
        data.get("customer_name"),
        data.get("user_name"),
        data.get("name"),
        user.get("name"),
        user.get("username"),
        data.get("user_username"),
        membership.get("name"),
    )
    plan_id = _first_str(
        data.get("plan_id"),
        data.get("variant_id"),
        membership.get("plan_id"),
        membership.get("variant_id"),
        _as_dict(data.get("plan")).get("id"),
    )
    membership_id = _first_str(
        data.get("membership_id"),
        membership.get("id"),
        data.get("id") if str(data.get("id") or "").startswith("mem_") else "",
    )
    payment_id = _first_str(
        data.get("id") if str(data.get("id") or "").startswith("pay_") else "",
        data.get("payment_id"),
    )
    application_id = _first_str(
        metadata.get("application_id"),
        data.get("application_id"),
        metadata.get("applicationId"),
    )
    session_id = membership_id or payment_id or _first_str(data.get("id"), event.get("id"))
    return {
        "email": email,
        "name": name,
        "plan_id": plan_id,
        "membership_id": membership_id,
        "payment_id": payment_id,
        "application_id": application_id or None,
        "session_id": session_id,
        "customer_id": _first_str(data.get("user_id"), user.get("id"), data.get("member_id")),
        "metadata": metadata,
    }


def event_type(event: dict) -> str:
    return str(event.get("type") or event.get("action") or event.get("event") or "").strip()
