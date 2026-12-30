"""Public diagnostic, membership application, and webinar registration.

Never claims private CRM, finance, or ads access. Observations from a public
URL are labeled as public. Sample findings are not presented as live results.
"""
from __future__ import annotations

from ..db import q1, jsonb
from .website import analyze_url

INDUSTRIES = {
    "roofing": "Investigate where estimates and job profit are lost.",
    "plumbing-hvac": "Dispatch, utilization, maintenance renewals, and pricing.",
    "real-estate": "Find viable opportunities already inside the company.",
    "agency": "Revenue grows but profit does not.",
    "professional-services": "Intelligence working before the owner wakes up.",
    "advisory": "Surface collections, capacity, and the morning constraint.",
    "ecommerce": "Contribution margin, creative fatigue, and checkout.",
    "construction": "Overruns, subcontractors, receivables, and estimating.",
    "consulting": "Acquisition, collections, delivery capacity, and expansion.",
}

REVENUE_BANDS = ["under_1m", "1m_5m", "5m_20m", "20m_50m", "over_50m"]


def verticals() -> list[dict]:
    return [{"slug": k, "promise": v} for k, v in INDUSTRIES.items()]


def _fetch_public_page(url: str) -> dict:
    return analyze_url(url)


def run_diagnostic(payload: dict) -> dict:
    industry = (payload.get("industry") or "professional-services").strip().lower()
    website = (payload.get("website") or "").strip()
    observations = []
    missing = [
        "Private CRM records",
        "Accounting and collections",
        "Advertising accounts",
        "Call recordings",
    ]
    page = None
    if website:
        page = _fetch_public_page(website if website.startswith("http") else f"https://{website}")
        if page.get("ok"):
            observations.append({
                "kind": "verified_public",
                "text": f"Public page responded {page['status_code']}. Title: {page.get('title') or 'none'}. Primary heading: {page.get('h1') or 'none'}.",
            })
            if page.get("h1"):
                observations.append({"kind": "verified_public", "text": f"Primary heading: {page.get('h1')}."})
            if page.get("ctas"):
                observations.append({"kind": "verified_public", "text": "Visible CTAs: " + ", ".join(page["ctas"][:6])})
            if page.get("form_fields"):
                observations.append({"kind": "verified_public", "text": "Form fields: " + ", ".join(page["form_fields"][:8])})
            observations.append({
                "kind": "verified_public",
                "text": f"Viewport tag: {'present' if page.get('viewport') else 'missing'}. Page weight {page.get('bytes')} bytes in {page.get('elapsed_ms')} ms.",
            })
            for gap in page.get("gaps") or []:
                observations.append({"kind": "verified_public", "text": gap})
            if not page.get("h1"):
                observations.append({
                    "kind": "verified_public",
                    "text": "The public homepage HTML did not expose a clear H1. Offer clarity should be reviewed visually.",
                })
        else:
            observations.append({
                "kind": "missing",
                "text": page.get("error") or "The public website could not be inspected.",
            })
    else:
        missing.append("Public website URL")

    promise = INDUSTRIES.get(industry, "Identify the operating constraint and the next implementation step.")
    hypotheses = [
        {"kind": "hypothesis", "text": promise},
        {"kind": "hypothesis", "text": "The highest-leverage issue may already sit inside follow-up, conversion, or collections rather than more traffic."},
        {"kind": "hypothesis", "text": "Without authorized system access, private performance cannot be confirmed."},
    ]
    public_evidence = [item["text"] for item in observations if item.get("kind") == "verified_public"][:4]
    if not public_evidence:
        public_evidence = ["No public page was inspected. These opportunities remain hypotheses."]
    opportunities = [
        {
            "title": "Investigate the stated objective before adding spend",
            "summary": (payload.get("objectives") or promise),
            "evidence": public_evidence,
        },
        {
            "title": "Separate the top constraint from unconfirmed private performance",
            "summary": (payload.get("challenges") or "The binding constraint cannot be confirmed without authorized systems."),
            "evidence": [
                "Private CRM, finance, and advertising data were not accessed.",
                "A membership workspace can investigate this after authorization.",
            ],
        },
    ]
    row = q1(
        """
        insert into funnel_diagnostics (website, industry, revenue_range, employees, objectives, challenges, observations, hypotheses, missing)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning *
        """,
        (
            website or None, industry, payload.get("revenue_range"), payload.get("employees"),
            payload.get("objectives"), payload.get("challenges"),
            jsonb(observations), jsonb(hypotheses), jsonb(missing),
        ),
    )
    return {
        "id": str(row["id"]),
        "industry": industry,
        "observations": observations,
        "hypotheses": hypotheses,
        "missing": missing,
        "opportunities": opportunities,
        "disclaimer": "This 90-day scaling plan uses only the information you submitted and any public page that could be fetched. It does not access private systems.",
        "next_step": "Qualified owners can apply for membership or register for the briefing.",
        "analyzer": page,
    }


def normalize_tier(payload: dict) -> str:
    raw = (payload.get("tier") or "private").strip().lower()
    return "portfolio" if raw == "portfolio" else "private"


def qualify_application(payload: dict) -> str:
    role = (payload.get("ownership_role") or "").lower()
    revenue = payload.get("revenue_range")
    ownerish = any(token in role for token in ("owner", "founder", "ceo", "principal", "partner", "president"))
    if not ownerish:
        return "nurture"
    if revenue in ("1m_5m", "5m_20m", "20m_50m", "over_50m"):
        return "qualified"
    if revenue == "under_1m":
        return "early"
    return "review"


def submit_application(payload: dict) -> dict:
    qualification = qualify_application(payload)
    tier = normalize_tier(payload)
    row = q1(
        """
        insert into membership_applications (
          full_name, email, company, website, industry, ownership_role, revenue_range,
          employees, objectives, constraints, systems, attribution, qualification, status, tier
        ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'received', %s)
        returning id, qualification, status, created_at, tier
        """,
        (
            payload["full_name"], payload["email"], payload["company"], payload.get("website"),
            payload["industry"], payload["ownership_role"], payload["revenue_range"],
            payload["employees"], payload.get("objectives"), payload.get("constraints"),
            payload.get("systems"), payload.get("attribution"), qualification, tier,
        ),
    )
    route = {
        "qualified": "consultation",
        "early": "90-day-plan",
        "nurture": "briefing",
        "review": "review",
    }[qualification]
    if tier == "portfolio":
        route = "private-review"
    next_step = (
        "A principal from the house will contact you to arrange Portfolio & Institutional admission."
        if tier == "portfolio"
        else "If fit is confirmed, continue to Private Membership enrollment."
    )
    return {
        "id": str(row["id"]),
        "qualification": qualification,
        "tier": tier,
        "route": route,
        "next_step": next_step,
        "message": (
            "Application received. Portfolio & Institutional admission is arranged privately. No outcome is promised at this stage."
            if tier == "portfolio"
            else "Application received. DealFlow will follow up using the contact you provided. No outcome is promised at this stage."
        ),
        "brief": {
            "title": f"30-Day Implementation Brief for {payload['company']}",
            "qualification": qualification,
            "objective": payload.get("objectives") or "Identify the binding operating constraint.",
            "constraint": payload.get("constraints") or "To be confirmed during discovery.",
            "first_30_days": [
                "Day 1: named CSM introduction and workspace discovery",
                "Day 7: authorize the first systems or import a labeled snapshot",
                "Day 14: first investigation with competing explanations",
                "Day 30: approval-gated intervention and a measured outcome",
            ],
            "note": "This brief is a planning preview. No outcome is promised at admission.",
        },
    }


def register_webinar(payload: dict) -> dict:
    row = q1(
        """
        insert into webinar_registrations (full_name, email, industry, revenue_range, employees, constraint_note, software)
        values (%s, %s, %s, %s, %s, %s, %s) returning id, created_at
        """,
        (
            payload["full_name"], payload["email"], payload.get("industry"),
            payload.get("revenue_range"), payload.get("employees"),
            payload.get("constraint_note"), payload.get("software"),
        ),
    )
    return {
        "id": str(row["id"]),
        "message": "Registration received. The briefing uses labeled simulations, not invented member results.",
        "agenda": [
            "Shared operating problems",
            "Why reactive AI and more software are insufficient",
            "Four industry demonstrations using the same platform",
            "Approval-controlled execution",
            "Membership, CSM, Academy, and network",
        ],
    }
