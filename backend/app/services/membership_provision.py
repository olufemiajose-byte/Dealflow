"""Idempotent $1,000 membership provisioning from Stripe or Whop checkout."""
from __future__ import annotations

import secrets

from ..db import execute, jsonb, q1
from .audit import record
from .membership import ensure_membership


def _event_seen(event_id: str | None, session_id: str | None) -> dict | None:
    if event_id:
        row = q1("select * from stripe_events where event_id = %s", (event_id,))
        if row:
            return row
    if session_id:
        membership = q1("select * from memberships where stripe_session_id = %s", (session_id,))
        if membership:
            return {"event_id": event_id, "result": {"org_id": str(membership["org_id"]), "duplicate": True}}
    return None


def provision_membership_workspace(
    *,
    email: str,
    full_name: str | None = None,
    application_id: str | None = None,
    session_id: str | None = None,
    customer_id: str | None = None,
    subscription_id: str | None = None,
    event_id: str | None = None,
    event_type: str = "membership.provisioned",
    company: str | None = None,
) -> dict:
    """Create or reuse the member org, user, and active membership record."""
    email = (email or "").strip().lower()
    seen = _event_seen(event_id, session_id)
    if seen:
        result = seen.get("result") or {}
        return {"provisioned": True, "duplicate": True, **result}

    application = None
    if application_id:
        application = q1("select * from membership_applications where id = %s", (application_id,))
    email = (
        (application or {}).get("email")
        or email
        or ""
    ).strip().lower()
    if not email:
        return {"provisioned": False, "reason": "missing_email"}

    existing_user = q1("select * from users where email = %s", (email,))
    if existing_user:
        org_id = str(existing_user["org_id"])
        user_id = str(existing_user["id"])
        existing_membership = q1("select * from memberships where org_id = %s", (org_id,))
        if existing_membership and existing_membership.get("status") == "active" and not event_id:
            return {
                "provisioned": True,
                "duplicate": True,
                "org_id": org_id,
                "user_id": user_id,
                "membership_id": str(existing_membership["id"]),
                "email": email,
            }
    elif application and application.get("converted_org_id"):
        org_id = str(application["converted_org_id"])
        user = q1("select * from users where org_id = %s order by created_at limit 1", (org_id,))
        user_id = str(user["id"]) if user else None
    else:
        company_name = company or (application or {}).get("company") or email.split("@")[0]
        org = q1(
            "insert into organizations (name, plan, stripe_customer_id, stripe_subscription_id) values (%s, 'member', %s, %s) returning id",
            (company_name, customer_id, subscription_id),
        )
        org_id = str(org["id"])
        resolved_name = full_name or (application or {}).get("full_name") or email.split("@")[0]
        user = q1(
            "insert into users (org_id, email, full_name, role_key) values (%s, %s, %s, 'established_operator') returning id",
            (org_id, email, resolved_name),
        )
        user_id = str(user["id"])
        execute("insert into profiles (org_id, user_id) values (%s, %s) on conflict do nothing", (org_id, user_id))

    execute(
        """
        update organizations
        set plan = 'member', stripe_customer_id = coalesce(%s, stripe_customer_id),
            stripe_subscription_id = coalesce(%s, stripe_subscription_id)
        where id = %s
        """,
        (customer_id, subscription_id, org_id),
    )
    membership = q1(
        """
        insert into memberships (
          org_id, application_id, plan, amount_cents, status, stripe_customer_id,
          stripe_subscription_id, stripe_session_id
        ) values (%s, %s, 'flagship_1000', 100000, 'active', %s, %s, %s)
        on conflict (org_id) do update set
          status = 'active',
          application_id = coalesce(excluded.application_id, memberships.application_id),
          stripe_customer_id = coalesce(excluded.stripe_customer_id, memberships.stripe_customer_id),
          stripe_subscription_id = coalesce(excluded.stripe_subscription_id, memberships.stripe_subscription_id),
          stripe_session_id = coalesce(excluded.stripe_session_id, memberships.stripe_session_id),
          updated_at = now()
        returning *
        """,
        (org_id, application_id, customer_id, subscription_id, session_id),
    )
    invite = q1(
        "select * from membership_invites where org_id = %s and email = %s order by created_at desc limit 1",
        (org_id, email),
    )
    if not invite:
        invite_token = secrets.token_urlsafe(24)
        invite = q1(
            """
            insert into membership_invites (org_id, user_id, email, token, status)
            values (%s, %s, %s, %s, 'pending')
            returning *
            """,
            (org_id, user_id, email, invite_token),
        )
    ensure_membership(org_id)
    if application_id:
        execute(
            """
            update membership_applications
            set status = 'converted', qualification = 'active_member',
                converted_org_id = %s, converted_at = now()
            where id = %s
            """,
            (org_id, application_id),
        )
    result = {
        "org_id": org_id,
        "user_id": user_id,
        "membership_id": str(membership["id"]),
        "invite_token": invite["token"],
        "application_id": str(application_id) if application_id else None,
        "email": email,
    }
    if event_id:
        q1(
            """
            insert into stripe_events (event_id, event_type, session_id, result)
            values (%s, %s, %s, %s)
            on conflict (event_id) do nothing
            returning event_id
            """,
            (event_id, event_type, session_id, jsonb(result)),
        )
    record(org_id, user_id, "membership.provisioned", {"application_id": application_id, "session_id": session_id})
    return {"provisioned": True, "duplicate": False, **result}


def provision_membership_from_checkout(session: dict, event_id: str | None = None) -> dict:
    metadata = session.get("metadata") or {}
    if metadata.get("membership") != "flagship_1000":
        return {"provisioned": False, "reason": "not_membership_checkout"}
    session_id = session.get("id")
    application_id = metadata.get("application_id") or session.get("client_reference_id")
    email = (
        session.get("customer_email")
        or (session.get("customer_details") or {}).get("email")
        or ""
    )
    return provision_membership_workspace(
        email=email,
        application_id=str(application_id) if application_id else None,
        session_id=session_id,
        customer_id=session.get("customer"),
        subscription_id=session.get("subscription"),
        event_id=event_id,
        event_type="checkout.session.completed",
        company=metadata.get("company"),
    )
