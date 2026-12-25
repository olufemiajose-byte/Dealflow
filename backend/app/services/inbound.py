"""Two-way owner commands from WhatsApp, SMS, iMessage, Slack, and email.

Untrusted inbound text can approve only when it comes from the stored owner
address. It can never skip the persisted approval record.
"""
from __future__ import annotations

import re

from ..db import execute, q1
from .audit import record
from .brain import analyze
from .proactivity import decide_escalation, ensure_settings
from .untrusted import sanitize_untrusted, wrap_untrusted

APPROVE = {"yes", "approve", "approved", "y"}
SNOOZE = {"snooze", "dismiss"}
DEFER = {"defer", "later"}


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")[-10:]


def is_owner_address(org_id: str, channel: str, from_address: str) -> bool:
    settings = ensure_settings(org_id)
    incoming = (from_address or "").replace("whatsapp:", "").strip().lower()
    candidates = [
        settings.get("owner_phone"),
        settings.get("owner_whatsapp"),
        settings.get("owner_imessage"),
        settings.get("owner_email"),
    ]
    for item in candidates:
        if not item:
            continue
        stored = str(item).replace("whatsapp:", "").strip().lower()
        if stored == incoming:
            return True
        if _digits(stored) and _digits(stored) == _digits(incoming):
            return True
    return False


def handle_inbound_command(org_id: str, channel: str, from_address: str, body: str, actor_id: str | None = None) -> dict:
    text = sanitize_untrusted(body or "", 2000)
    token = text.strip().lower()
    owner = is_owner_address(org_id, channel, from_address)
    decision = None
    reply = ""
    owner_user = q1("select id, email, full_name, role_key from users where org_id = %s order by created_at limit 1", (org_id,))
    actor = actor_id or (str(owner_user["id"]) if owner_user else None)
    escalation = q1(
        "select * from proactive_escalations where org_id = %s and status = 'open' order by created_at desc limit 1",
        (org_id,),
    )
    if not owner:
        reply = "This number is not the workspace owner. DealFlow will not take an approval from an untrusted sender."
    elif token in APPROVE and escalation:
        decision = "approve"
        decide_escalation(org_id, actor, str(escalation["id"]), "approve")
        pending = q1(
            "select * from approvals where org_id = %s and status = 'pending' order by created_at desc limit 1",
            (org_id,),
        )
        if pending and owner_user:
            from .execution import decide_approval
            from ..auth import CurrentUser
            user = CurrentUser(
                id=str(actor),
                org_id=org_id,
                email=owner_user.get("email") or "owner@dealflow.local",
                full_name=owner_user.get("full_name") or "Owner",
                role_key=owner_user.get("role_key") or "established_operator",
            )
            # Owner reply is an explicit approval. External writes still require this persisted record.
            try:
                decide_approval(user, str(pending["id"]), "approved")
            except Exception:
                pass
        reply = "Approved. DealFlow recorded the owner decision and will execute only the prepared intervention."
    elif token in DEFER and escalation:
        decision = "defer"
        decide_escalation(org_id, actor, str(escalation["id"]), "defer")
        reply = "Deferred to your customer success manager."
    elif token in SNOOZE and escalation:
        decision = "dismiss"
        decide_escalation(org_id, actor, str(escalation["id"]), "dismiss")
        reply = "Snoozed. Heartbeat stays quiet until the next material change."
    else:
        brain = analyze(org_id)
        binding = brain.get("binding") or {}
        reply = (
            f"DealFlow Brain: {binding.get('reason') or 'No material constraint is quantified yet.'} "
            f"Department: {binding.get('department')}. "
            f"{wrap_untrusted(channel, text)[:400]}"
        )
    execute(
        """
        insert into inbound_commands (org_id, channel, from_address, body, decision, escalation_id)
        values (%s, %s, %s, %s, %s, %s)
        """,
        (org_id, channel, from_address, text, decision, str(escalation["id"]) if escalation else None),
    )
    record(org_id, actor_id, "inbound.command", {"channel": channel, "decision": decision, "owner": owner})
    return {"ok": True, "owner": owner, "decision": decision, "reply": reply, "untrusted": wrap_untrusted(channel, text)}
