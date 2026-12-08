"""Developer and homebuilder permit follow-through skill.

Flags recorded permit deadlines and blockers from firm data or provider-neutral
inputs, applies source-attributed stored policy or supplied official
instructions, prepares the exact next step and a county email draft when
recorded recipient and evidence support it, and returns confirmation-gated
proposed actions compatible with services/actions.py.

Never invents permit statuses, official links, or county contacts, and never
claims live portal retrieval or outbound email delivery without a configured
authorized connector.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Optional, Protocol

from fastapi import HTTPException
from pydantic import BaseModel, Field

from ..db import q, q1

ALLOWED_PERMIT_ACTIONS = frozenset({"save_draft", "create_task", "set_next_action"})

PERMIT_KEYWORDS = (
    "permit",
    "plan check",
    "resubmittal",
    "entitlement",
    "grading",
    "building dept",
    "building department",
    "zoning",
    "site plan",
    "stormwater",
    "septic",
    "impact fee",
    "inspection",
    "subdivision",
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_URL_RE = re.compile(r"https?://[^\s<>)\"']+")
_PERMIT_NO_RE = re.compile(
    r"(?:permit|application|case|project)\s*(?:#|no\.?|number|id)?\s*[:#]?\s*([A-Z0-9][A-Z0-9_-]{3,30})",
    re.IGNORECASE,
)
_BLOCKER_LINE_RE = re.compile(
    r"(?:blocker|blocked by|hold|deficiency|comment)\s*:\s*([^\n]+?)(?=(?:\s+(?:county|reviewer|email|portal|permit)\b[^.\n]*:)|$)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Provider integration protocols (unconfigured until customer names provider)
# ---------------------------------------------------------------------------

class PermitPortalConnector(Protocol):
    """Adapter point for authorized municipal/county permit portal systems
    (e.g. Accela Civic Platform, OpenGov Permitting, Tyler EnerGov)."""

    provider_name: str

    def fetch_permit_status(self, jurisdiction: str, permit_number: str) -> dict[str, Any]: ...


class OutboundEmailConnector(Protocol):
    """Adapter point for authorized outbound email delivery
    (e.g. Gmail/Google Workspace, Microsoft Graph, SendGrid)."""

    provider_name: str

    def send_email(self, to: str, subject: str, body: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Provider-neutral input models
# ---------------------------------------------------------------------------

class PermitRecordIn(BaseModel):
    permit_number: Optional[str] = Field(default=None, max_length=100)
    permit_type: Optional[str] = Field(default=None, max_length=120)
    project_name: Optional[str] = Field(default=None, max_length=300)
    property_address: Optional[str] = Field(default=None, max_length=300)
    parcel_apn: Optional[str] = Field(default=None, max_length=80)
    jurisdiction: Optional[str] = Field(default=None, max_length=160)
    county: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=20)
    recorded_status: Optional[str] = Field(default=None, max_length=120)
    deadline: Optional[date] = None
    deadline_label: Optional[str] = Field(default=None, max_length=200)
    blocker: Optional[str] = Field(default=None, max_length=1000)
    official_portal_url: Optional[str] = Field(default=None, max_length=500)
    source_system: Optional[str] = Field(default=None, max_length=100)
    source_record_id: Optional[str] = Field(default=None, max_length=160)


class CountyContactIn(BaseModel):
    name: Optional[str] = Field(default=None, max_length=160)
    department: Optional[str] = Field(default=None, max_length=200)
    email: Optional[str] = Field(default=None, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=60)
    source_ref: Optional[str] = Field(default=None, max_length=300)


class PolicySourceIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    instructions: str = Field(min_length=1, max_length=8000)
    source_ref: str = Field(min_length=1, max_length=300)
    source_type: str = Field(default="official_instructions", max_length=60)
    official_url: Optional[str] = Field(default=None, max_length=500)


class PermitFollowThroughIn(BaseModel):
    deal_id: Optional[str] = Field(default=None, max_length=80)
    permit: Optional[PermitRecordIn] = None
    county_contact: Optional[CountyContactIn] = None
    policy_sources: list[PolicySourceIn] = Field(default_factory=list, max_length=20)
    include_org_knowledge: bool = True
    as_of_date: Optional[date] = None
    due_soon_days: int = Field(default=7, ge=1, le=90)


# ---------------------------------------------------------------------------
# Tool schema for parent COO chat integration (ready to append to COO_TOOLS)
# ---------------------------------------------------------------------------

PERMIT_FOLLOWTHROUGH_TOOL: dict[str, Any] = {
    "name": "permit_followthrough",
    "description": (
        "Flag a recorded permit deadline and blocker for a developer or homebuilder project, "
        "apply source-attributed stored policy or supplied official instructions, and prepare "
        "the exact next step and a county email draft with confirmation-gated actions."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "deal_id": {"type": "string", "description": "Optional DealFlow project/deal UUID."},
            "permit": {
                "type": "object",
                "description": "Optional provider-neutral permit record from any customer system.",
                "properties": {
                    "permit_number": {"type": "string"},
                    "permit_type": {"type": "string"},
                    "project_name": {"type": "string"},
                    "property_address": {"type": "string"},
                    "parcel_apn": {"type": "string"},
                    "jurisdiction": {"type": "string"},
                    "county": {"type": "string"},
                    "state": {"type": "string"},
                    "recorded_status": {"type": "string"},
                    "deadline": {"type": "string", "description": "ISO date YYYY-MM-DD."},
                    "deadline_label": {"type": "string"},
                    "blocker": {"type": "string"},
                    "official_portal_url": {"type": "string"},
                    "source_system": {"type": "string"},
                    "source_record_id": {"type": "string"},
                },
            },
            "county_contact": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "department": {"type": "string"},
                    "email": {"type": "string"},
                    "phone": {"type": "string"},
                    "source_ref": {"type": "string"},
                },
            },
            "policy_sources": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "instructions": {"type": "string"},
                        "source_ref": {"type": "string"},
                        "source_type": {"type": "string"},
                        "official_url": {"type": "string"},
                    },
                    "required": ["title", "instructions", "source_ref"],
                },
            },
            "due_soon_days": {"type": "integer", "default": 7},
        },
    },
}


# ---------------------------------------------------------------------------
# Pure evaluation helpers
# ---------------------------------------------------------------------------

def _clean(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _is_valid_email(email: Optional[str]) -> bool:
    if not email:
        return False
    return bool(_EMAIL_RE.fullmatch(email.strip()))


def _is_permit_text(text: str) -> bool:
    lower = text.lower()
    return any(kw in lower for kw in PERMIT_KEYWORDS)


def _coerce_date(val: Any) -> Optional[date]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        try:
            return date.fromisoformat(val.strip()[:10])
        except ValueError:
            return None
    return None


def _extract_policy_steps(instructions: str, max_steps: int = 4) -> list[str]:
    steps: list[str] = []
    for raw_line in instructions.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        cleaned = re.sub(r"^(?:[-*•]|\d+[.)])\s*", "", line).strip()
        if len(cleaned) >= 12:
            steps.append(cleaned[:240])
        if len(steps) >= max_steps:
            break
    if not steps and instructions.strip():
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", instructions.strip()) if len(s.strip()) >= 12]
        steps = [s[:240] for s in sentences[:max_steps]]
    return steps


def _jurisdiction_label(permit: dict[str, Any]) -> Optional[str]:
    if permit.get("jurisdiction"):
        return permit["jurisdiction"]
    county = permit.get("county")
    state = permit.get("state")
    if county and state:
        return f"{county} County, {state}" if "county" not in county.lower() else f"{county}, {state}"
    if county:
        return f"{county} County" if "county" not in county.lower() else county
    return None


def _classify_deadline(deadline: Optional[date], today: date, due_soon_days: int) -> tuple[str, Optional[int]]:
    if deadline is None:
        return "none_recorded", None
    delta = (deadline - today).days
    if delta < 0:
        return "overdue", delta
    if delta == 0:
        return "due_today", 0
    if delta <= due_soon_days:
        return "due_soon", delta
    return "upcoming", delta


def _build_county_email_draft(
    permit: dict[str, Any],
    contact: dict[str, Any],
    applied_sources: list[dict[str, Any]],
    deadline_flag: str,
    days_until: Optional[int],
    official_links: list[str],
) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    missing: list[str] = []
    email = _clean(contact.get("email"))
    if not _is_valid_email(email):
        missing.append("recorded_county_recipient_email")

    evidence_present = any(
        _clean(permit.get(k))
        for k in ("permit_number", "property_address", "parcel_apn", "blocker")
    ) or permit.get("deadline") is not None
    if not evidence_present:
        missing.append("recorded_permit_evidence")

    if missing:
        return None, {
            "ready": False,
            "missing_fields": missing,
            "reason": (
                "County email draft withheld until both a recorded recipient email and "
                "recorded permit evidence (permit number, address/APN, deadline, or blocker) are present."
            ),
        }

    jurisdiction = _jurisdiction_label(permit) or "County Permitting"
    permit_type = _clean(permit.get("permit_type")) or "permit"
    permit_number = _clean(permit.get("permit_number"))
    project_name = _clean(permit.get("project_name"))
    address = _clean(permit.get("property_address"))
    apn = _clean(permit.get("parcel_apn"))
    deadline = permit.get("deadline")
    deadline_label = _clean(permit.get("deadline_label")) or "recorded deadline"
    blocker = _clean(permit.get("blocker"))
    recorded_status = _clean(permit.get("recorded_status"))

    subject_parts = [f"Permit follow-up ({permit_type})"]
    if permit_number:
        subject_parts.append(f"#{permit_number}")
    if address:
        subject_parts.append(address)
    elif project_name:
        subject_parts.append(project_name)
    subject = " | ".join(subject_parts)[:180]

    greeting_target = _clean(contact.get("name")) or _clean(contact.get("department")) or f"{jurisdiction} Permitting Team"
    lines = [f"Hello {greeting_target},", ""]

    intro = f"We are following up on our {permit_type}"
    if permit_number:
        intro += f" (Permit/Application #{permit_number})"
    if project_name:
        intro += f" for {project_name}"
    if address:
        intro += f" at {address}"
    if apn:
        intro += f" (APN {apn})"
    intro += "."
    lines.append(intro)

    if recorded_status:
        lines.append(f"Our latest recorded status is: {recorded_status}.")

    if deadline is not None:
        if deadline_flag == "overdue":
            lines.append(
                f"Our records show the {deadline_label} was {deadline.isoformat()} ({abs(days_until or 0)} days ago)."
            )
        elif deadline_flag == "due_today":
            lines.append(f"Our records show the {deadline_label} is today, {deadline.isoformat()}.")
        else:
            lines.append(f"Our records show the {deadline_label} is {deadline.isoformat()}.")

    if blocker:
        lines.append(f"Current recorded blocker on our side: {blocker}.")
        lines.append(
            "Please confirm the exact items or formatting required to clear this hold and confirm where to submit the updated package."
        )
    else:
        lines.append(
            "Please confirm the current review status and whether any additional documents or fees are needed before the deadline."
        )

    if applied_sources:
        first_src = applied_sources[0]
        ref_line = f"We are preparing our response based on {first_src['title']} (source: {first_src['source_ref']})."
        lines.append(ref_line)

    if official_links:
        lines.append(f"Reference portal/link on file: {official_links[0]}")

    lines.extend(["", "Thank you,", "Project Permitting Team"])
    body = "\n".join(lines)

    draft = {
        "to": email,
        "recipient_name": _clean(contact.get("name")),
        "department": _clean(contact.get("department")),
        "recipient_source_ref": _clean(contact.get("source_ref")) or "supplied_county_contact",
        "subject": subject,
        "body": body,
        "send_status": "draft_only_no_email_connector",
    }
    return draft, {"ready": True, "missing_fields": [], "reason": "Recorded recipient and permit evidence present."}


def evaluate_permit_followthrough(
    *,
    permit: dict[str, Any],
    county_contact: dict[str, Any] | None = None,
    policy_sources: list[dict[str, Any]] | None = None,
    deal_id: str | None = None,
    as_of_date: date | None = None,
    due_soon_days: int = 7,
    permit_connector: PermitPortalConnector | None = None,
    email_connector: OutboundEmailConnector | None = None,
) -> dict[str, Any]:
    """Pure, deterministic evaluation of developer/homebuilder permit follow-through."""
    today = as_of_date or date.today()
    contact = dict(county_contact or {})
    sources_in = list(policy_sources or [])

    normalized_permit = {
        "permit_number": _clean(permit.get("permit_number")),
        "permit_type": _clean(permit.get("permit_type")),
        "project_name": _clean(permit.get("project_name")),
        "property_address": _clean(permit.get("property_address")),
        "parcel_apn": _clean(permit.get("parcel_apn")),
        "jurisdiction": _jurisdiction_label(permit),
        "county": _clean(permit.get("county")),
        "state": _clean(permit.get("state")),
        "recorded_status": _clean(permit.get("recorded_status")) or "unrecorded",
        "deadline": _coerce_date(permit.get("deadline")),
        "deadline_label": _clean(permit.get("deadline_label")),
        "blocker": _clean(permit.get("blocker")),
        "official_portal_url": _clean(permit.get("official_portal_url")),
        "source_system": _clean(permit.get("source_system")) or "dealflow",
        "source_record_id": _clean(permit.get("source_record_id")),
    }

    has_any_permit_signal = any(
        [
            normalized_permit["permit_number"],
            normalized_permit["permit_type"],
            normalized_permit["deadline"] is not None,
            normalized_permit["blocker"],
            normalized_permit["recorded_status"] != "unrecorded",
        ]
    )

    deadline_flag, days_until = _classify_deadline(normalized_permit["deadline"], today, due_soon_days)
    blocker_flagged = bool(normalized_permit["blocker"])
    deadline_urgent = deadline_flag in ("overdue", "due_today", "due_soon")

    applied_sources: list[dict[str, Any]] = []
    policy_steps: list[str] = []
    official_links: list[str] = []

    if normalized_permit["official_portal_url"]:
        official_links.append(normalized_permit["official_portal_url"])

    for src in sources_in:
        instructions = _clean(src.get("instructions")) or ""
        source_ref = _clean(src.get("source_ref")) or "unattributed_source"
        title = _clean(src.get("title")) or "Permit Policy"
        source_type = _clean(src.get("source_type")) or "official_instructions"
        url = _clean(src.get("official_url"))
        if url and url not in official_links:
            official_links.append(url)
        for found_url in _URL_RE.findall(instructions):
            cleaned_url = found_url.rstrip(".,;)")
            if cleaned_url not in official_links:
                official_links.append(cleaned_url)
        applied_sources.append(
            {
                "title": title,
                "source_type": source_type,
                "source_ref": source_ref,
                "official_url": url,
                "excerpt": instructions[:400],
            }
        )
        for step in _extract_policy_steps(instructions, max_steps=3):
            if step not in policy_steps:
                policy_steps.append(step)

    data_gaps: list[str] = []
    if normalized_permit["recorded_status"] == "unrecorded":
        data_gaps.append("No recorded permit status; do not assume approval or pending review without checking the portal or county.")
    if normalized_permit["deadline"] is None:
        data_gaps.append("No recorded permit deadline.")
    if not normalized_permit["permit_number"]:
        data_gaps.append("No recorded permit or application number.")
    if not applied_sources:
        data_gaps.append("No stored permit policy or supplied official instructions found for this jurisdiction.")
    if not _is_valid_email(_clean(contact.get("email"))):
        data_gaps.append("No recorded county recipient email on file.")

    county_draft, draft_eligibility = _build_county_email_draft(
        normalized_permit, contact, applied_sources, deadline_flag, days_until, official_links
    )

    # Determine status and exact next step
    if not has_any_permit_signal:
        status = "no_recorded_permit_data"
        next_action_text = (
            "Record the permit number, jurisdiction, deadline, and county contact from your project tracker before running follow-through."
        )
        due_in_days = 1
    elif deadline_urgent or blocker_flagged:
        if county_draft is not None:
            status = "action_required"
            permit_ref = f"permit #{normalized_permit['permit_number']}" if normalized_permit["permit_number"] else (
                normalized_permit["permit_type"] or "permit"
            )
            if blocker_flagged:
                next_action_text = (
                    f"Review and send county follow-up email to {county_draft['to']} regarding {permit_ref} blocker: "
                    f"{normalized_permit['blocker']}"
                )
            else:
                next_action_text = (
                    f"Review and send county follow-up email to {county_draft['to']} ahead of the "
                    f"{normalized_permit['deadline'].isoformat()} deadline for {permit_ref}."
                )
        else:
            status = "blocked_missing_evidence"
            if blocker_flagged:
                next_action_text = (
                    f"Resolve recorded permit blocker ({normalized_permit['blocker']}) and record the county permitting "
                    "contact email so a follow-up draft can be prepared."
                )
            else:
                next_action_text = (
                    f"Confirm requirements for the {normalized_permit['deadline'].isoformat()} permit deadline and record "
                    "the county permitting contact email."
                )
        if deadline_flag in ("overdue", "due_today"):
            due_in_days = 0
        elif days_until is not None:
            due_in_days = max(0, min(days_until, 1))
        else:
            due_in_days = 1
    else:
        status = "on_track"
        if normalized_permit["deadline"] is not None:
            next_action_text = (
                f"Monitor recorded permit deadline on {normalized_permit['deadline'].isoformat()} "
                f"({days_until} days out) and verify submittal package against stored policy."
            )
            due_in_days = max(1, min(days_until or 7, 7))
        else:
            next_action_text = "Confirm permit review milestones and record the next deadline."
            due_in_days = 3

    if policy_steps and status in ("action_required", "blocked_missing_evidence"):
        owner_note = f"Per {applied_sources[0]['source_ref']}: {policy_steps[0]}"
    elif official_links:
        owner_note = f"Check recorded official portal before sending: {official_links[0]}"
    else:
        owner_note = "Upload the jurisdiction permit SOP or official instructions to Knowledge so future follow-ups cite exact steps."

    # Build confirmation-gated proposed actions compatible with services/actions.py
    proposed_actions: list[dict[str, Any]] = []
    if county_draft is not None:
        draft_doc_body_lines = [
            f"To: {county_draft['to']}",
            f"Recipient Source: {county_draft['recipient_source_ref']}",
            f"Subject: {county_draft['subject']}",
            f"Send Status: {county_draft['send_status']}",
            "",
            county_draft["body"],
        ]
        if applied_sources:
            draft_doc_body_lines.extend(
                ["", "Attributed Policy Sources:"]
                + [f"- {s['title']} ({s['source_ref']})" for s in applied_sources]
            )
        save_payload: dict[str, Any] = {
            "title": county_draft["subject"][:200],
            "doc_type": "county_permit_email_draft",
            "body": "\n".join(draft_doc_body_lines),
        }
        if deal_id:
            save_payload["deal_id"] = deal_id
        proposed_actions.append(
            {
                "type": "save_draft",
                "label": f"Save county email draft: {county_draft['subject'][:50]}",
                "payload": save_payload,
            }
        )

    if status in ("action_required", "blocked_missing_evidence"):
        task_title = f"Permit follow-up: {next_action_text}"[:300]
        task_payload: dict[str, Any] = {
            "title": task_title,
            "due_in_days": due_in_days,
        }
        if deal_id:
            task_payload["deal_id"] = deal_id
        proposed_actions.append(
            {
                "type": "create_task",
                "label": f"Create task: {task_title[:50]}",
                "payload": task_payload,
            }
        )

    if deal_id and status != "no_recorded_permit_data":
        proposed_actions.append(
            {
                "type": "set_next_action",
                "label": f"Set next action: {next_action_text[:50]}",
                "payload": {
                    "deal_id": deal_id,
                    "next_action": next_action_text[:500],
                    "due_in_days": due_in_days,
                },
            }
        )

    # Operator summary (periods and commas only, no em/en dashes)
    summary_parts: list[str] = []
    project_label = (
        normalized_permit["project_name"]
        or normalized_permit["property_address"]
        or (f"Permit {normalized_permit['permit_number']}" if normalized_permit["permit_number"] else "Project permit")
    )
    if deadline_flag == "overdue":
        summary_parts.append(
            f"{project_label} has an overdue permit deadline from {normalized_permit['deadline'].isoformat()} ({abs(days_until or 0)} days past due)."
        )
    elif deadline_flag == "due_today":
        summary_parts.append(f"{project_label} has a permit deadline due today, {normalized_permit['deadline'].isoformat()}.")
    elif deadline_flag == "due_soon":
        summary_parts.append(
            f"{project_label} has a permit deadline on {normalized_permit['deadline'].isoformat()} ({days_until} days remaining)."
        )
    elif status == "no_recorded_permit_data":
        summary_parts.append("No recorded permit deadline, blocker, or identifier was found in the supplied or stored data.")
    else:
        summary_parts.append(f"{project_label} permit review evaluated from recorded firm data.")

    if blocker_flagged:
        summary_parts.append(f"Recorded blocker: {normalized_permit['blocker']}.")
    if applied_sources:
        summary_parts.append(f"Applied {len(applied_sources)} source-attributed policy reference(s).")
    if county_draft is not None:
        summary_parts.append(f"County email draft prepared for {county_draft['to']} (not sent, confirmation required to save).")
    else:
        summary_parts.append("County email draft not generated because recorded recipient email or permit evidence is missing.")

    connector_capabilities = {
        "permit_portal_connector": {
            "configured": permit_connector is not None,
            "provider": getattr(permit_connector, "provider_name", None) if permit_connector else None,
            "can_fetch_live_status": permit_connector is not None,
            "note": (
                f"Configured with {permit_connector.provider_name}."
                if permit_connector
                else "No authorized permit portal connector configured (e.g. Accela, OpenGov, Tyler EnerGov). Using recorded firm data only."
            ),
        },
        "email_connector": {
            "configured": email_connector is not None,
            "provider": getattr(email_connector, "provider_name", None) if email_connector else None,
            "can_send_email": email_connector is not None,
            "note": (
                f"Configured with {email_connector.provider_name}."
                if email_connector
                else "No authorized outbound email connector configured (e.g. Gmail, Microsoft Graph, SendGrid). Drafts are saved for manual review and sending."
            ),
        },
    }

    return {
        "skill": "developer_permit_followthrough",
        "status": status,
        "summary": " ".join(summary_parts),
        "permit_assessment": {
            "deal_id": deal_id,
            "project_name": normalized_permit["project_name"],
            "property_address": normalized_permit["property_address"],
            "parcel_apn": normalized_permit["parcel_apn"],
            "jurisdiction": normalized_permit["jurisdiction"],
            "permit_number": normalized_permit["permit_number"],
            "permit_type": normalized_permit["permit_type"],
            "recorded_status": normalized_permit["recorded_status"],
            "deadline": normalized_permit["deadline"].isoformat() if normalized_permit["deadline"] else None,
            "deadline_label": normalized_permit["deadline_label"],
            "days_until_deadline": days_until,
            "deadline_flag": deadline_flag,
            "blocker": normalized_permit["blocker"],
            "blocker_flagged": blocker_flagged,
            "official_links": official_links,
            "source_system": normalized_permit["source_system"],
            "source_record_id": normalized_permit["source_record_id"],
            "data_gaps": data_gaps,
        },
        "policy_guidance": {
            "has_policy_basis": bool(applied_sources),
            "applied_sources": applied_sources,
            "steps_from_policy": policy_steps,
        },
        "next_step": {
            "action": next_action_text,
            "due_in_days": due_in_days,
            "owner_note": owner_note,
        },
        "county_email_draft": county_draft,
        "draft_eligibility": draft_eligibility,
        "connector_capabilities": connector_capabilities,
        "proposed_actions": proposed_actions,
    }


# ---------------------------------------------------------------------------
# Org-scoped DB hydration helpers
# ---------------------------------------------------------------------------

def _search_org_permit_policies(
    org_id: str,
    jurisdiction: Optional[str],
    permit_type: Optional[str],
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Find org-scoped stored permit policies in knowledge_items without falling
    back to unrelated account knowledge."""
    terms = [t for t in ("permit", jurisdiction or "", permit_type or "") if t.strip()]
    query_text = " ".join(terms)
    rows = q(
        """
        select id, kind, content, source_ref, created_at,
               ts_rank(content_tsv, plainto_tsquery('english', %s)) as rank
        from knowledge_items
        where org_id = %s
          and kind in ('sop', 'document', 'criteria', 'lesson')
          and (
            content_tsv @@ plainto_tsquery('english', %s)
            or content ilike %s
            or coalesce(source_ref, '') ilike %s
          )
        order by rank desc, created_at desc
        limit %s
        """,
        (query_text, org_id, query_text, "%permit%", "%permit%", limit),
    )
    results: list[dict[str, Any]] = []
    for row in rows:
        content = row.get("content") or ""
        if not _is_permit_text(content) and not _is_permit_text(row.get("source_ref") or ""):
            continue
        source_ref = _clean(row.get("source_ref")) or f"knowledge_item:{row['id']}"
        urls = _URL_RE.findall(content)
        results.append(
            {
                "title": f"Stored {row['kind']} ({source_ref})"[:200],
                "instructions": content,
                "source_ref": f"{source_ref} [knowledge_item:{row['id']}]",
                "source_type": "stored_policy",
                "official_url": urls[0].rstrip(".,;)") if urls else None,
            }
        )
    return results


def _hydrate_from_deal(org_id: str, deal_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load org-scoped deal, property, open permit tasks, and notes."""
    deal = q1(
        """
        select d.id, d.title, d.stage, d.next_action, d.next_action_due,
               p.apn as property_apn, p.address as property_address,
               p.county as property_county, p.state as property_state,
               c.first_name as contact_first_name, c.last_name as contact_last_name,
               c.email as contact_email, c.phone as contact_phone,
               c.contact_type as contact_type, c.id as contact_id
        from deals d
        left join properties p on p.id = d.property_id and p.org_id = d.org_id
        left join contacts c on c.id = d.primary_contact_id and c.org_id = d.org_id
        where d.id = %s and d.org_id = %s
        """,
        (deal_id, org_id),
    )
    if not deal:
        raise HTTPException(404, "Deal not found")

    tasks = q(
        """
        select id, title, due_date
        from tasks
        where org_id = %s and deal_id = %s and not done
        order by due_date asc nulls last, created_at desc
        limit 25
        """,
        (org_id, deal_id),
    )
    notes = q(
        """
        select id, body, created_at
        from notes
        where org_id = %s and deal_id = %s
        order by created_at desc
        limit 20
        """,
        (org_id, deal_id),
    )

    permit_data: dict[str, Any] = {
        "project_name": deal.get("title"),
        "property_address": deal.get("property_address"),
        "parcel_apn": deal.get("property_apn"),
        "county": deal.get("property_county"),
        "state": deal.get("property_state"),
        "source_system": "dealflow",
        "source_record_id": str(deal["id"]),
    }
    contact_data: dict[str, Any] = {}

    # Check open permit-related tasks first for deadline and label
    permit_tasks = [t for t in tasks if _is_permit_text(t.get("title") or "")]
    if permit_tasks:
        first_task = permit_tasks[0]
        if first_task.get("due_date"):
            permit_data["deadline"] = first_task["due_date"]
            permit_data["deadline_label"] = first_task["title"]
        if not permit_data.get("permit_type"):
            permit_data["permit_type"] = "permit"

    # Fall back to deal next_action if it is permit-related and no task deadline was found
    if not permit_data.get("deadline") and deal.get("next_action") and _is_permit_text(deal["next_action"]):
        permit_data["deadline"] = deal.get("next_action_due")
        permit_data["deadline_label"] = deal.get("next_action")

    # Extract explicit recorded permit number, blocker, portal URL, or county email from deal notes
    for note in notes:
        body = note.get("body") or ""
        if not permit_data.get("permit_number"):
            m = _PERMIT_NO_RE.search(body)
            if m:
                permit_data["permit_number"] = m.group(1)
        if not permit_data.get("blocker"):
            m = _BLOCKER_LINE_RE.search(body)
            if m:
                permit_data["blocker"] = m.group(1).strip()[:500]
        if not permit_data.get("official_portal_url"):
            urls = _URL_RE.findall(body)
            if urls:
                permit_data["official_portal_url"] = urls[0].rstrip(".,;)")
        if not contact_data.get("email") and _is_permit_text(body):
            emails = _EMAIL_RE.findall(body)
            if emails:
                contact_data["email"] = emails[0]
                contact_data["source_ref"] = f"deal_note:{note['id']}"

    # If primary contact is a vendor/county contact with an email and no note email was found
    if not contact_data.get("email") and deal.get("contact_email") and deal.get("contact_type") == "vendor":
        full_name = f"{deal.get('contact_first_name') or ''} {deal.get('contact_last_name') or ''}".strip() or None
        contact_data = {
            "name": full_name,
            "email": deal["contact_email"],
            "phone": deal.get("contact_phone"),
            "source_ref": f"deal_contact:{deal['contact_id']}",
        }

    return permit_data, contact_data


def run_permit_followthrough(
    org_id: str,
    payload: PermitFollowThroughIn | dict[str, Any],
    *,
    user_id: str | None = None,
) -> dict[str, Any]:
    """Primary callable entrypoint for API routes and parent COO chat dispatch."""
    req = payload if isinstance(payload, PermitFollowThroughIn) else PermitFollowThroughIn.model_validate(payload)

    merged_permit: dict[str, Any] = {}
    merged_contact: dict[str, Any] = {}

    if req.deal_id:
        db_permit, db_contact = _hydrate_from_deal(org_id, req.deal_id)
        merged_permit.update({k: v for k, v in db_permit.items() if v is not None})
        merged_contact.update({k: v for k, v in db_contact.items() if v is not None})

    if req.permit is not None:
        for k, v in req.permit.model_dump(exclude_none=True).items():
            merged_permit[k] = v

    if req.county_contact is not None:
        for k, v in req.county_contact.model_dump(exclude_none=True).items():
            merged_contact[k] = v

    policy_sources: list[dict[str, Any]] = [s.model_dump() for s in req.policy_sources]
    if req.include_org_knowledge:
        jurisdiction = _jurisdiction_label(merged_permit)
        stored = _search_org_permit_policies(org_id, jurisdiction, merged_permit.get("permit_type"))
        policy_sources.extend(stored)

    return evaluate_permit_followthrough(
        permit=merged_permit,
        county_contact=merged_contact,
        policy_sources=policy_sources,
        deal_id=req.deal_id,
        as_of_date=req.as_of_date,
        due_soon_days=req.due_soon_days,
    )


def list_flagged_permit_deals(
    org_id: str,
    *,
    as_of_date: date | None = None,
    due_soon_days: int = 7,
) -> list[dict[str, Any]]:
    """Scan active org deals for recorded permit deadlines or blockers."""
    today = as_of_date or date.today()
    deals = q(
        """
        select d.id, d.title, d.stage, d.next_action, d.next_action_due,
               p.address as property_address, p.county as property_county, p.state as property_state
        from deals d
        left join properties p on p.id = d.property_id and p.org_id = d.org_id
        where d.org_id = %s and d.status = 'active'
        order by d.updated_at desc
        limit 100
        """,
        (org_id,),
    )
    if not deals:
        return []

    deal_ids = [str(d["id"]) for d in deals]
    tasks = q(
        """
        select deal_id, title, due_date
        from tasks
        where org_id = %s and deal_id = any(%s) and not done
        order by due_date asc nulls last
        """,
        (org_id, deal_ids),
    )
    notes = q(
        """
        select deal_id, body
        from notes
        where org_id = %s and deal_id = any(%s)
        order by created_at desc
        """,
        (org_id, deal_ids),
    )

    tasks_by_deal: dict[str, list[dict[str, Any]]] = {}
    for t in tasks:
        tasks_by_deal.setdefault(str(t["deal_id"]), []).append(t)
    notes_by_deal: dict[str, list[dict[str, Any]]] = {}
    for n in notes:
        notes_by_deal.setdefault(str(n["deal_id"]), []).append(n)

    flagged: list[dict[str, Any]] = []
    for d in deals:
        did = str(d["id"])
        permit_tasks = [t for t in tasks_by_deal.get(did, []) if _is_permit_text(t.get("title") or "")]
        deadline: Optional[date] = None
        deadline_label: Optional[str] = None
        if permit_tasks and permit_tasks[0].get("due_date"):
            deadline = _coerce_date(permit_tasks[0]["due_date"])
            deadline_label = permit_tasks[0]["title"]
        elif d.get("next_action") and _is_permit_text(d["next_action"]):
            deadline = _coerce_date(d.get("next_action_due"))
            deadline_label = d["next_action"]

        blocker: Optional[str] = None
        for n in notes_by_deal.get(did, []):
            m = _BLOCKER_LINE_RE.search(n.get("body") or "")
            if m and _is_permit_text(n.get("body") or ""):
                blocker = m.group(1).strip()[:300]
                break

        deadline_flag, days_until = _classify_deadline(deadline, today, due_soon_days)
        if deadline_flag in ("overdue", "due_today", "due_soon") or blocker:
            flagged.append(
                {
                    "deal_id": did,
                    "project_name": d["title"],
                    "stage": d["stage"],
                    "property_address": d.get("property_address"),
                    "jurisdiction": _jurisdiction_label({"county": d.get("property_county"), "state": d.get("property_state")}),
                    "deadline": deadline.isoformat() if deadline else None,
                    "deadline_label": deadline_label,
                    "deadline_flag": deadline_flag,
                    "days_until_deadline": days_until,
                    "blocker": blocker,
                }
            )
    return flagged
