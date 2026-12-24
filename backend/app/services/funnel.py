"""Public diagnostic, membership application, and webinar registration.

Never claims private CRM, finance, or ads access. Observations from a public
URL are labeled as public. Sample findings are not presented as live results.
"""
from __future__ import annotations

import re

import httpx

from ..db import q1, jsonb
from .untrusted import is_public_http_url, sanitize_untrusted

INDUSTRIES = {
    "roofing": "Investigate where estimates and job profit are lost.",
    "plumbing-hvac": "Dispatch, utilization, maintenance renewals, and pricing.",
    "real-estate": "Find viable opportunities already inside the company.",
    "agency": "Revenue grows but profit does not.",
    "professional-services": "Intelligence working before the owner wakes up.",
    "ecommerce": "Contribution margin, creative fatigue, and checkout.",
    "construction": "Overruns, subcontractors, receivables, and estimating.",
    "consulting": "Acquisition, collections, delivery capacity, and expansion.",
}

REVENUE_BANDS = ["under_1m", "1m_5m", "5m_20m", "20m_50m", "over_50m"]


def verticals() -> list[dict]:
    return [{"slug": k, "promise": v} for k, v in INDUSTRIES.items()]


def _fetch_public_page(url: str) -> dict:
    if not is_public_http_url(url):
        return {"ok": False, "error": "Only public http(s) URLs can be inspected."}
    try:
        with httpx.Client(follow_redirects=True, timeout=8.0, headers={"User-Agent": "DealFlowDiagnostic/1.0"}) as client:
            res = client.get(url)
        text = sanitize_untrusted(res.text[:20000], limit=20000)
        title = ""
        m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
        if m:
            title = re.sub(r"\s+", " ", m.group(1)).strip()[:200]
        h1 = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.I | re.S)
        if m:
            h1 = re.sub("<[^>]+>", "", m.group(1))
            h1 = re.sub(r"\s+", " ", h1).strip()[:200]
        return {
            "ok": res.status_code < 400,
            "status_code": res.status_code,
            "final_url": str(res.url),
            "title": title,
            "h1": h1,
            "bytes": len(res.content),
        }
    except Exception as exc:
        return {"ok": False, "error": f"Public fetch failed: {exc.__class__.__name__}"}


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
        "disclaimer": "This diagnostic uses only the information you submitted and any public page that could be fetched. It does not access private systems.",
        "next_step": "Qualified owners can apply for membership or register for the briefing.",
    }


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
    row = q1(
        """
        insert into membership_applications (
          full_name, email, company, website, industry, ownership_role, revenue_range,
          employees, objectives, constraints, systems, attribution, qualification, status
        ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'received')
        returning id, qualification, status, created_at
        """,
        (
            payload["full_name"], payload["email"], payload["company"], payload.get("website"),
            payload["industry"], payload["ownership_role"], payload["revenue_range"],
            payload["employees"], payload.get("objectives"), payload.get("constraints"),
            payload.get("systems"), payload.get("attribution"), qualification,
        ),
    )
    route = {
        "qualified": "consultation",
        "early": "diagnostic",
        "nurture": "briefing",
        "review": "review",
    }[qualification]
    return {
        "id": str(row["id"]),
        "qualification": qualification,
        "route": route,
        "message": "Application received. DealFlow will follow up using the contact you provided. No outcome is promised at this stage.",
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
