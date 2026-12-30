"""Public membership enrollment checkout.

Whop is the primary $1,000/month path when WHOP_CHECKOUT_URL or WHOP_PLAN_ID
is set. Stripe remains a secondary fallback when Stripe membership keys are
configured and Whop is not. Payment is never simulated.
"""
from __future__ import annotations

import logging
import secrets
import uuid
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx
from fastapi import HTTPException

from ..config import get_settings
from ..db import q1

log = logging.getLogger("dealflow.membership_checkout")

UNCONFIGURED_MESSAGE = (
    "Membership enrollment checkout activates once Whop (or Stripe fallback) "
    "billing is configured on this host — your application & CSM brief are saved"
)

WHOP_CHECKOUT_API = "https://api.whop.com/api/v1/checkout_configurations"
WHOP_LEGACY_CHECKOUT_API = "https://api.whop.com/api/v5/checkout_configurations"


def stripe_checkout_configured() -> bool:
    s = get_settings()
    return bool(s.stripe_secret_key and s.stripe_membership_price_id)


def whop_checkout_configured() -> bool:
    s = get_settings()
    return bool(s.whop_checkout_url or s.whop_plan_id)


def checkout_configured() -> bool:
    return whop_checkout_configured() or stripe_checkout_configured()


def _direct_whop_checkout_url(email: str, application_id: str) -> str:
    s = get_settings()
    base = (s.whop_checkout_url or "").strip()
    if not base and s.whop_plan_id:
        base = f"https://whop.com/checkout/{s.whop_plan_id}"
    parts = urlsplit(base)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    if email:
        query["email"] = email
    if application_id:
        query["metadata[application_id]"] = application_id
        query["metadata[membership]"] = "flagship_1000"
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def _whop_api_checkout_url(email: str, application_id: str, company: str) -> str | None:
    s = get_settings()
    if not (s.whop_api_key and s.whop_plan_id):
        return None
    redirect = (s.app_base_url or "").rstrip("/")
    payload = {
        "account_id": s.whop_company_id or None,
        "company_id": s.whop_company_id or None,
        "variant_id": s.whop_plan_id,
        "plan_id": s.whop_plan_id,
        "metadata": {
            "application_id": application_id,
            "membership": "flagship_1000",
            "company": company or "",
            "email": email,
        },
    }
    if redirect:
        payload["redirect_url"] = f"{redirect}/apply?enrollment=success"
    headers = {
        "Authorization": f"Bearer {s.whop_api_key}",
        "Content-Type": "application/json",
    }
    for endpoint in (WHOP_CHECKOUT_API, WHOP_LEGACY_CHECKOUT_API):
        try:
            with httpx.Client(timeout=15.0) as client:
                res = client.post(endpoint, headers=headers, json=payload)
            if res.status_code >= 400:
                continue
            body = res.json() if res.content else {}
            url = (
                body.get("purchase_url")
                or body.get("checkout_url")
                or body.get("url")
                or (body.get("data") or {}).get("purchase_url")
            )
            if url:
                return str(url)
        except Exception:
            log.info("Whop checkout configuration API unavailable; using plan checkout URL")
            continue
    return None


def _whop_checkout_response(row: dict) -> dict:
    email = (row.get("email") or "").strip()
    application_id = str(row["id"])
    url = _whop_api_checkout_url(email, application_id, row.get("company") or "")
    if not url:
        url = _direct_whop_checkout_url(email, application_id)
    return {
        "configured": True,
        "live": True,
        "provider": "whop",
        "checkout_url": url,
        "url": url,
        "application_id": application_id,
        "message": "Checkout session created.",
    }


def _stripe_checkout_response(row: dict) -> dict:
    s = get_settings()
    from stripe import StripeClient

    client = StripeClient(s.stripe_secret_key)
    base = (s.app_base_url or "http://localhost:8000").rstrip("/")
    session = client.v1.checkout.sessions.create(
        params={
            "mode": "subscription",
            "line_items": [{"price": s.stripe_membership_price_id, "quantity": 1}],
            "success_url": f"{base}/apply?enrollment=success",
            "cancel_url": f"{base}/apply?enrollment=cancelled",
            "customer_email": row["email"],
            "client_reference_id": str(row["id"]),
            "metadata": {
                "application_id": str(row["id"]),
                "company": row.get("company") or "",
                "membership": "flagship_1000",
            },
            "subscription_data": {
                "metadata": {
                    "application_id": str(row["id"]),
                    "membership": "flagship_1000",
                }
            },
            "integration_identifier": f"dealflow_membership_{secrets.token_hex(4)}",
        }
    )
    url = getattr(session, "url", None) or (session.get("url") if isinstance(session, dict) else None)
    if not url:
        raise HTTPException(502, "Stripe did not return a checkout URL")
    return {
        "configured": True,
        "live": True,
        "provider": "stripe",
        "checkout_url": url,
        "url": url,
        "application_id": str(row["id"]),
        "message": "Checkout session created.",
    }


def create_membership_checkout(application_id: str, email: str) -> dict:
    try:
        uuid.UUID(str(application_id))
    except ValueError:
        raise HTTPException(404, "Application not found")
    row = q1(
        "select id, email, company, full_name, tier from membership_applications where id = %s",
        (application_id,),
    )
    if not row or (row.get("email") or "").strip().lower() != email.strip().lower():
        raise HTTPException(404, "Application not found")
    if (row.get("tier") or "private") == "portfolio":
        return {
            "configured": False,
            "live": False,
            "provider": None,
            "checkout_url": None,
            "url": None,
            "application_id": str(row["id"]),
            "message": "Portfolio & Institutional admission is arranged privately. There is no public checkout for this membership.",
        }

    if whop_checkout_configured():
        return _whop_checkout_response(row)
    if stripe_checkout_configured():
        return _stripe_checkout_response(row)
    return {
        "configured": False,
        "live": False,
        "provider": None,
        "checkout_url": None,
        "url": None,
        "application_id": str(row["id"]),
        "message": UNCONFIGURED_MESSAGE,
    }
