"""Executive voice-call approval loop. Separate from the legacy real-estate dialer."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException

from ..db import execute, jsonb, q1
from .audit import record
from .proactivity import _in_quiet_hours, decide_escalation, ensure_settings
from .telephony import TwilioConnector, is_mock, telephony_settings


def spoken_brief(brief: dict) -> str:
    discovered = (brief.get("discovered") or brief.get("finding") or "A material finding is ready.")[:280]
    why = (brief.get("why_it_matters") or "")[:220]
    return (
        "This is DealFlow with an executive approval request. "
        f"{discovered} {why} "
        "Press 1 to approve and execute. Press 2 to defer to your customer success manager. "
        "Press 3 to snooze. You can also say approve, defer, or snooze."
    )


def place_executive_call(org_id: str, user_id: str | None, brief: dict, escalation_id: str | None = None, respect_quiet_hours: bool = True) -> dict:
    settings = ensure_settings(org_id)
    consent = settings.get("consent") or {}
    hour = datetime.now(timezone.utc).hour
    if not consent.get("voice"):
        return {"ok": False, "status": "skipped_no_consent"}
    if respect_quiet_hours and _in_quiet_hours(settings, hour):
        return {"ok": False, "status": "skipped_quiet_hours"}
    phone = settings.get("owner_phone")
    if not phone:
        return {"ok": False, "status": "skipped_not_configured", "detail": "Owner phone is not set."}
    if is_mock() or not telephony_settings().get("from_number"):
        return {"ok": False, "status": "skipped_not_configured", "detail": "Live Twilio is not configured."}
    connector = TwilioConnector()
    spoken = spoken_brief(brief)
    result = connector.place_executive_call(phone, org_id, escalation_id)
    execute(
        """
        insert into executive_voice_calls (org_id, escalation_id, to_number, provider_sid, status, spoken_brief)
        values (%s, %s, %s, %s, %s, %s)
        """,
        (org_id, escalation_id, phone, result.get("sid"), result.get("status") or "queued", spoken),
    )
    record(org_id, user_id, "voice.executive_call", {"sid": result.get("sid"), "escalation_id": escalation_id})
    return {"ok": True, "spoken_brief": spoken, **result}


def handle_voice_decision(org_id: str, digits: str | None, speech: str | None, escalation_id: str | None, actor_id: str | None = None) -> dict:
    token = (digits or "").strip()
    spoken = (speech or "").strip().lower()
    decision = None
    if token == "1" or spoken in {"approve", "yes", "approved"}:
        decision = "approve"
    elif token == "2" or "defer" in spoken:
        decision = "defer"
    elif token == "3" or "snooze" in spoken:
        decision = "dismiss"
    if not decision:
        return {"ok": False, "decision": None, "prompt": "Please press 1 to approve, 2 to defer, or 3 to snooze."}
    if not escalation_id:
        raise HTTPException(404, "No escalation is attached to this call.")
    row = decide_escalation(org_id, actor_id or org_id, escalation_id, decision)
    execute(
        """
        update executive_voice_calls
        set decision = %s, decided_at = now(), status = 'completed'
        where org_id = %s and escalation_id = %s
        """,
        (decision, org_id, escalation_id),
    )
    record(org_id, actor_id, "voice.decision", {"decision": decision, "escalation_id": escalation_id})
    return {"ok": True, "decision": decision, "escalation": row}
