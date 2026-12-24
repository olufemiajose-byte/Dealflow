"""Public membership enrollment checkout.

Creates a real Stripe Checkout Session when STRIPE_SECRET_KEY and
STRIPE_MEMBERSHIP_PRICE_ID are set. Otherwise returns an honest unconfigured
state. Payment is never simulated.
"""
from __future__ import annotations

import secrets
import uuid

from fastapi import HTTPException

from ..config import get_settings
from ..db import q1

UNCONFIGURED_MESSAGE = (
    "Membership enrollment checkout activates once Stripe billing keys are "
    "configured on this host — your application & CSM brief are saved"
)


def checkout_configured() -> bool:
    s = get_settings()
    return bool(s.stripe_secret_key and s.stripe_membership_price_id)


def create_membership_checkout(application_id: str, email: str) -> dict:
    try:
        uuid.UUID(str(application_id))
    except ValueError:
        raise HTTPException(404, "Application not found")
    row = q1(
        "select id, email, company, full_name from membership_applications where id = %s",
        (application_id,),
    )
    if not row or (row.get("email") or "").strip().lower() != email.strip().lower():
        raise HTTPException(404, "Application not found")

    if not checkout_configured():
        return {
            "configured": False,
            "url": None,
            "application_id": str(row["id"]),
            "message": UNCONFIGURED_MESSAGE,
        }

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
        "url": url,
        "application_id": str(row["id"]),
        "message": "Checkout session created.",
    }
