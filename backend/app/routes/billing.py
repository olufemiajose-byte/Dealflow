"""Subscription billing. Stripe owns payment state; we mirror the plan.

Code-complete behind env: STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET,
STRIPE_PRICE_ID_PRO. Without them, billing reports itself unconfigured and
every org stays on the founder plan. DealFlow never processes real estate
transaction money; the only payment in the product is the subscription.
"""
from fastapi import APIRouter, Depends, HTTPException

from ..auth import CurrentUser, get_current_user
from ..config import get_settings
from ..db import q1

router = APIRouter(prefix="/api/billing", tags=["billing"])


def _stripe():
    s = get_settings()
    if not s.stripe_secret_key:
        raise HTTPException(503, "Billing is not configured yet. Set the Stripe keys to enable subscriptions.")
    import stripe
    stripe.api_key = s.stripe_secret_key
    return stripe


@router.get("/status")
def status(user: CurrentUser = Depends(get_current_user)):
    s = get_settings()
    org = q1("select plan, stripe_customer_id, plan_renews_at from organizations where id = %s", (user.org_id,))
    return {
        "configured": bool(s.stripe_secret_key and s.stripe_price_id_pro),
        "plan": org["plan"],
        "has_customer": bool(org.get("stripe_customer_id")),
    }


@router.post("/checkout")
def checkout(user: CurrentUser = Depends(get_current_user)):
    s = get_settings()
    stripe = _stripe()
    if not s.stripe_price_id_pro:
        raise HTTPException(503, "No price configured. Set STRIPE_PRICE_ID_PRO.")
    base = s.app_base_url or "http://localhost:8000"
    session = stripe.checkout.Session.create(
        mode="subscription",
        line_items=[{"price": s.stripe_price_id_pro, "quantity": 1}],
        success_url=f"{base}/settings?billing=success",
        cancel_url=f"{base}/settings?billing=cancelled",
        customer_email=user.email,
        metadata={"org_id": user.org_id},
        subscription_data={"metadata": {"org_id": user.org_id}},
    )
    return {"url": session.url}


@router.post("/portal")
def portal(user: CurrentUser = Depends(get_current_user)):
    s = get_settings()
    stripe = _stripe()
    org = q1("select stripe_customer_id from organizations where id = %s", (user.org_id,))
    if not org.get("stripe_customer_id"):
        raise HTTPException(404, "No billing profile yet. Subscribe first.")
    session = stripe.billing_portal.Session.create(
        customer=org["stripe_customer_id"],
        return_url=f"{s.app_base_url or 'http://localhost:8000'}/settings",
    )
    return {"url": session.url}
