"""Membership, named CSM, onboarding, network, and verified recognition."""
from __future__ import annotations

from datetime import datetime, timezone

from ..db import q, q1, execute, jsonb

CSM_ROSTER = [
    ("Alex Rivera", "alex.rivera@dealflow.app"),
    ("Sam Okonkwo", "sam.okonkwo@dealflow.app"),
    ("Priya Shah", "priya.shah@dealflow.app"),
]

ONBOARDING_STEPS = [
    {"day": "1", "title": "Discovery and CSM introduction", "status": "pending"},
    {"day": "1-3", "title": "Core connections", "status": "pending"},
    {"day": "3-7", "title": "Baseline and first investigation", "status": "pending"},
    {"day": "8-14", "title": "Approved strategies", "status": "pending"},
    {"day": "15-21", "title": "Team training", "status": "pending"},
    {"day": "22-30", "title": "Outcome review and ongoing priorities", "status": "pending"},
]

REVENUE_THRESHOLDS = [
    "$1M", "$5M", "$10M", "$20M", "$50M", "$100M", "$500M", "$1B",
]
LOYALTY_MARKS = ["6 months", "1 year", "2 years", "3 years", "5 years", "10 years"]


def ensure_membership(org_id: str) -> dict:
    assignment = q1("select * from csm_assignments where org_id = %s", (org_id,))
    if not assignment:
        name, email = "Sam Okonkwo", "sam.okonkwo@dealflow.app"
        assignment = q1(
            "insert into csm_assignments (org_id, csm_name, csm_email) values (%s, %s, %s) returning *",
            (org_id, name, email),
        )
    plan = q1("select * from onboarding_plans where org_id = %s", (org_id,))
    if not plan:
        plan = q1(
            "insert into onboarding_plans (org_id, steps) values (%s, %s) returning *",
            (org_id, jsonb(ONBOARDING_STEPS)),
        )
    _refresh_onboarding(org_id)
    _ensure_achievements(org_id)
    return membership_snapshot(org_id)


def _refresh_onboarding(org_id: str) -> None:
    plan = q1("select * from onboarding_plans where org_id = %s", (org_id,))
    if not plan:
        return
    steps = list(plan.get("steps") or ONBOARDING_STEPS)
    profile = q1("select completed_at from profiles where org_id = %s limit 1", (org_id,))
    connections = q1(
        "select count(*) as n from connections where org_id = %s and status = 'connected'",
        (org_id,),
    ) or {"n": 0}
    investigation = q1("select id from investigations where org_id = %s limit 1", (org_id,))
    approved = q1("select id from approvals where org_id = %s and status = 'approved' limit 1", (org_id,))
    outcome = q1("select id from outcomes where org_id = %s limit 1", (org_id,))
    flags = [
        bool(profile and profile.get("completed_at")),
        int(connections["n"]) >= 2,
        bool(investigation),
        bool(approved),
        False,  # team training is a human CSM step
        bool(outcome),
    ]
    prior_complete = True
    for i, done in enumerate(flags):
        if i < len(steps):
            already = steps[i].get("status") == "complete"
            complete = already or (bool(done) and prior_complete)
            steps[i]["status"] = "complete" if complete else "pending"
            prior_complete = complete
    status = "complete" if all(s.get("status") == "complete" for s in steps) else "in_progress"
    execute(
        "update onboarding_plans set steps = %s, status = %s where org_id = %s",
        (jsonb(steps), status, org_id),
    )


def _ensure_achievements(org_id: str) -> None:
    for label in REVENUE_THRESHOLDS:
        execute(
            """
            insert into achievements (org_id, kind, threshold_label, status, evidence)
            values (%s, 'revenue', %s, 'locked', %s)
            on conflict (org_id, kind, threshold_label) do nothing
            """,
            (org_id, label, jsonb({"reason": "Requires verified collections, baseline, and conservative attribution."})),
        )
    org = q1("select created_at from organizations where id = %s", (org_id,))
    created = org["created_at"] if org else datetime.now(timezone.utc)
    age_days = (datetime.now(timezone.utc) - created).days if created else 0
    loyalty_days = {"6 months": 182, "1 year": 365, "2 years": 730, "3 years": 1095, "5 years": 1825, "10 years": 3650}
    for label in LOYALTY_MARKS:
        eligible = age_days >= loyalty_days[label]
        execute(
            """
            insert into achievements (org_id, kind, threshold_label, status, evidence)
            values (%s, 'loyalty', %s, %s, %s)
            on conflict (org_id, kind, threshold_label) do update set
              status = case when achievements.status = 'awarded' then 'awarded' else excluded.status end
            """,
            (
                org_id, label, "eligible" if eligible else "locked",
                jsonb({"membership_age_days": age_days, "note": "Loyalty recognition is time-based and is not purchasable."}),
            ),
        )


def toggle_onboarding_step(org_id: str, index: int, complete: bool) -> dict:
    plan = q1("select * from onboarding_plans where org_id = %s", (org_id,))
    if not plan:
        ensure_membership(org_id)
        plan = q1("select * from onboarding_plans where org_id = %s", (org_id,))
    steps = list(plan.get("steps") or ONBOARDING_STEPS)
    if index < 0 or index >= len(steps):
        from fastapi import HTTPException
        raise HTTPException(422, "Unknown onboarding step")
    steps[index]["status"] = "complete" if complete else "pending"
    status = "complete" if all(s.get("status") == "complete" for s in steps) else "in_progress"
    execute("update onboarding_plans set steps = %s, status = %s where org_id = %s", (jsonb(steps), status, org_id))
    return membership_snapshot(org_id)


def prepare_csm_agenda(org_id: str) -> dict:
    from .investigation import latest_finding
    from .execution import list_work
    finding = latest_finding(org_id)
    work = list_work(org_id)
    pending = [a for a in work.get("approvals") or [] if a.get("status") == "pending"]
    agenda = [
        "Review the current investigated finding.",
        finding.get("finding") if finding else "No investigation is on file yet.",
        f"Pending approvals: {len(pending)}.",
        "Confirm the next approved intervention and the review date.",
    ]
    return {"csm": q1("select * from csm_assignments where org_id = %s", (org_id,)), "agenda": agenda}


def save_company_profile(org_id: str, payload: dict) -> dict:
    q1(
        """
        insert into company_profiles (org_id, legal_name, website, industry, annual_revenue, employees, goals, constraints, team_notes, learned_outcomes, updated_at)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
        on conflict (org_id) do update set
          legal_name = excluded.legal_name,
          website = excluded.website,
          industry = excluded.industry,
          annual_revenue = excluded.annual_revenue,
          employees = excluded.employees,
          goals = excluded.goals,
          constraints = excluded.constraints,
          team_notes = excluded.team_notes,
          learned_outcomes = excluded.learned_outcomes,
          updated_at = now()
        returning org_id
        """,
        (
            org_id, payload.get("legal_name"), payload.get("website"), payload.get("industry"),
            payload.get("annual_revenue"), payload.get("employees"), payload.get("goals"),
            payload.get("constraints"), payload.get("team_notes"), payload.get("learned_outcomes"),
        ),
    )
    return membership_snapshot(org_id)


def membership_snapshot(org_id: str) -> dict:
    return {
        "csm": q1("select * from csm_assignments where org_id = %s", (org_id,)),
        "onboarding": q1("select * from onboarding_plans where org_id = %s", (org_id,)),
        "profile": q1("select * from company_profiles where org_id = %s", (org_id,)),
        "achievements": sorted(
            q("select * from achievements where org_id = %s", (org_id,)),
            key=lambda a: (
                0 if a["kind"] == "revenue" else 1,
                REVENUE_THRESHOLDS.index(a["threshold_label"]) if a["threshold_label"] in REVENUE_THRESHOLDS
                else LOYALTY_MARKS.index(a["threshold_label"]) if a["threshold_label"] in LOYALTY_MARKS
                else 99,
            ),
        ),
        "membership_price": {"amount": 1000, "currency": "usd", "interval": "month", "note": "Flagship membership. Enrollment checkout activates once Stripe billing keys are configured."},
    }


def network_snapshot(org_id: str, filters: dict | None = None) -> dict:
    filters = filters or {}
    circles = q("select * from network_circles order by name")
    revenue = filters.get("revenue_band")
    industry = filters.get("industry")
    objective = filters.get("objective")
    if revenue and revenue != "all":
        circles = [c for c in circles if c.get("revenue_band") in (None, "all", revenue)]
    if industry and industry != "all":
        circles = [c for c in circles if c.get("industry") in (None, "all", industry)]
    if objective and objective != "all":
        circles = [c for c in circles if c.get("objective") in (None, "all", objective)]
    events = q("select * from network_events order by starts_at")
    rsvps = q("select * from network_rsvps where org_id = %s", (org_id,))
    rsvp_by_event = {str(r["event_id"]): r for r in rsvps}
    for event in events:
        event["rsvp"] = rsvp_by_event.get(str(event["id"]))
    return {
        "circles": circles,
        "introductions": q("select * from network_introductions where org_id = %s order by created_at desc", (org_id,)),
        "events": events,
        "note": "Introductions require mutual consent. RSVP is stored for this workspace.",
        "org_id": org_id,
    }


def request_introduction(org_id: str, user_id: str, target_label: str, circle_slug: str | None = None) -> dict:
    return q1(
        """
        insert into network_introductions (org_id, requested_by, target_label, circle_slug, status)
        values (%s, %s, %s, %s, 'pending') returning *
        """,
        (org_id, user_id, target_label, circle_slug),
    )


def decide_introduction(org_id: str, intro_id: str, status: str) -> dict:
    if status not in {"accepted", "declined"}:
        from fastapi import HTTPException
        raise HTTPException(422, "Introduction decision must be accepted or declined")
    execute(
        "update network_introductions set status = %s where id = %s and org_id = %s",
        (status, intro_id, org_id),
    )
    return q1("select * from network_introductions where id = %s and org_id = %s", (intro_id, org_id))


def toggle_rsvp(org_id: str, user_id: str, event_id: str) -> dict:
    existing = q1(
        "select * from network_rsvps where org_id = %s and user_id = %s and event_id = %s",
        (org_id, user_id, event_id),
    )
    if existing:
        execute("delete from network_rsvps where id = %s", (existing["id"],))
        return {"event_id": event_id, "status": "cancelled"}
    return q1(
        """
        insert into network_rsvps (org_id, user_id, event_id, status)
        values (%s, %s, %s, 'going') returning *
        """,
        (org_id, user_id, event_id),
    )
