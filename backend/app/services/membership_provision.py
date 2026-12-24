"""Idempotent $1,000 membership provisioning from Stripe checkout."""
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


def provision_membership_from_checkout(session: dict, event_id: str | None = None) -> dict:
    metadata = session.get("metadata") or {}
    if metadata.get("membership") != "flagship_1000":
        return {"provisioned": False, "reason": "not_membership_checkout"}
    session_id = session.get("id")
    seen = _event_seen(event_id, session_id)
    if seen:
        result = seen.get("result") or {}
        return {"provisioned": True, "duplicate": True, **result}

    application_id = metadata.get("application_id") or session.get("client_reference_id")
    application = None
    if application_id:
        application = q1("select * from membership_applications where id = %s", (application_id,))
    email = (
        (application or {}).get("email")
        or session.get("customer_email")
        or session.get("customer_details", {}).get("email")
        or ""
    ).strip().lower()
    if not email:
        return {"provisioned": False, "reason": "missing_email"}

    existing_user = q1("select * from users where email = %s", (email,))
    if existing_user:
        org_id = str(existing_user["org_id"])
        user_id = str(existing_user["id"])
    elif application and application.get("converted_org_id"):
        org_id = str(application["converted_org_id"])
        user = q1("select * from users where org_id = %s order by created_at limit 1", (org_id,))
        user_id = str(user["id"]) if user else None
    else:
        company = (application or {}).get("company") or email.split("@")[0]
        org = q1(
            "insert into organizations (name, plan, stripe_customer_id, stripe_subscription_id) values (%s, 'member', %s, %s) returning id",
            (company, session.get("customer"), session.get("subscription")),
        )
        org_id = str(org["id"])
        full_name = (application or {}).get("full_name") or email.split("@")[0]
        user = q1(
            "insert into users (org_id, email, full_name, role_key) values (%s, %s, %s, 'established_operator') returning id",
            (org_id, email, full_name),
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
        (session.get("customer"), session.get("subscription"), org_id),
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
        (org_id, application_id, session.get("customer"), session.get("subscription"), session_id),
    )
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
            values (%s, 'checkout.session.completed', %s, %s)
            on conflict (event_id) do nothing
            returning event_id
            """,
            (event_id, session_id, jsonb(result)),
        )
    record(org_id, user_id, "membership.provisioned", {"application_id": application_id, "session_id": session_id})
    return {"provisioned": True, "duplicate": False, **result}
