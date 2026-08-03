"""The AI cold caller.

Works a dialer session's queue the way a trained caller would: opens with
the script, reacts to the seller, qualifies motivation, and books the next
step. Every call produces a transcript, a disposition, and a summary that
lands on the contact and the activity log.

With a live voice provider this becomes a streaming voice agent (the slot is
services/telephony.py). Until then it runs the conversation as a simulation:
the AI plays both sides against the contact's real record, which exercises
the entire pipeline (queue, transcripts, dispositions, follow-ups) before
any carrier is wired. Mock mode with no API key generates deterministic
transcripts.

Hard rules: never dial a DNC contact, respect calling hours, and a dnc
outcome writes back to the contact as a permanent stop.
"""
import hashlib
import random
from datetime import datetime
from typing import Any

from ..db import q1, execute, log_activity, jsonb
from .anthropic_client import complete, ai_available

# Local calling window; outside it the AI refuses to dial. Override with
# AI_CALLER_HOURS=start-end (24h) to match the operator's market timezone.
import os as _os

def _hours() -> tuple[int, int]:
    raw = _os.environ.get("AI_CALLER_HOURS", "9-20")
    try:
        start, end = raw.split("-")
        return int(start), int(end)
    except Exception:
        return 9, 20

CALLING_HOURS = _hours()

DISPOSITIONS = ["no_answer", "voicemail", "not_interested", "callback", "interested", "dnc"]


def within_calling_hours(now: datetime | None = None) -> bool:
    start, end = _hours()
    hour = (now or datetime.now()).hour
    return start <= hour < end


def _mock_transcript(contact: dict, script: str | None) -> dict[str, Any]:
    first = contact.get("first_name") or "there"
    rng = random.Random(int(hashlib.sha256(str(contact.get("id")).encode()).hexdigest()[:8], 16))
    disposition = rng.choices(
        ["no_answer", "voicemail", "not_interested", "callback", "interested"],
        weights=[35, 20, 20, 15, 10],
    )[0]
    opening = (script or "Hi, this is DealFlow calling about your property. Do you have a minute?").split("\n")[0]
    if disposition == "no_answer":
        transcript = [{"speaker": "system", "text": "No answer after six rings."}]
        summary = "No answer. Queued for a second attempt on a different day-part."
    elif disposition == "voicemail":
        transcript = [
            {"speaker": "ai", "text": f"Hi {first}, " + opening + " I will send a short text with the details. No pressure either way."},
        ]
        summary = "Voicemail left, follow-up text recommended."
    elif disposition == "not_interested":
        transcript = [
            {"speaker": "ai", "text": f"Hi {first}, " + opening},
            {"speaker": "contact", "text": "Not interested, thanks."},
            {"speaker": "ai", "text": "Understood, thank you for the time. If anything changes the offer stands."},
        ]
        summary = "Clean no. Filed, no further attempts this quarter."
    elif disposition == "callback":
        transcript = [
            {"speaker": "ai", "text": f"Hi {first}, " + opening},
            {"speaker": "contact", "text": "I am at work, call me this evening."},
            {"speaker": "ai", "text": "Will do. I will call after six. Thank you."},
        ]
        summary = "Asked for an evening callback. Task created."
    else:
        transcript = [
            {"speaker": "ai", "text": f"Hi {first}, " + opening},
            {"speaker": "contact", "text": "Maybe. What kind of number are we talking about?"},
            {"speaker": "ai", "text": "Fair question. We make firm cash offers after a quick look at the parcel. If I send it today, would you look it over?"},
            {"speaker": "contact", "text": "Sure, send it."},
        ]
        summary = "Interested. Wants the offer in writing. Move to qualification and send the offer letter."
    return {"disposition": disposition, "transcript": transcript, "summary": summary, "duration": rng.randint(20, 210)}


def run_ai_call(org_id: str, user_id: str, call: dict, script: str | None) -> dict[str, Any]:
    contact = q1("select * from contacts where id = %s and org_id = %s", (call["contact_id"], org_id)) or {}
    if contact.get("dnc"):
        return {"error": "Contact is on the do-not-call list. The AI will not dial."}
    if not within_calling_hours():
        return {"error": "Outside calling hours (9am to 8pm). The AI caller waits."}

    # Live carrier path: place the real call and let the Twilio voice loop
    # (/api/webhooks/twilio/voice/ai) run the conversation turn by turn.
    from .telephony import TwilioConnector, is_mock
    if not is_mock():
        dial = TwilioConnector().place_call(contact["phone"], ai_call_id=str(call["id"]))
        execute(
            "update calls set status = 'in_progress', started_at = now(), provider_sid = %s where id = %s",
            (dial.get("sid"), call["id"]),
        )
        log_activity(org_id, "ai_action", f"AI call dialing {contact.get('first_name')} {contact.get('last_name')}", contact_id=contact.get("id"), created_by=user_id)
        return {"ok": True, "disposition": "dialing", "summary": "Live call placed. The transcript files when the call ends.", "transcript": []}

    result = _mock_transcript(contact, script)
    if ai_available():
        deal = q1("select title, stage, value from deals where id = %s", (call.get("deal_id"),)) if call.get("deal_id") else None
        response = complete(
            org_id, user_id,
            system=(
                "You simulate a realistic outbound cold call for a real estate operator, playing BOTH sides. "
                "The AI caller follows the script's intent, stays honest, takes no for an answer immediately, "
                "and never pressures. Output strict JSON: {\"disposition\": one of "
                f"{DISPOSITIONS}, \"transcript\": [{{\"speaker\": \"ai\"|\"contact\", \"text\": str}}], "
                "\"summary\": one sentence, \"duration\": seconds int}. "
                "Vary outcomes realistically; most cold calls do not connect or convert. "
                "No em dashes anywhere."
            ),
            messages=[{"role": "user", "content": (
                f"Script: {script or 'default seller opening'}\n"
                f"Contact: {contact.get('first_name')} {contact.get('last_name')}, type {contact.get('contact_type')}\n"
                f"Deal context: {deal or 'none'}"
            )}],
            tier="drafting",
            max_tokens=900,
        )
        if response["text"]:
            import json as _json
            try:
                text = response["text"]
                start, end = text.find("{"), text.rfind("}")
                parsed = _json.loads(text[start:end + 1])
                if parsed.get("disposition") in DISPOSITIONS and parsed.get("transcript"):
                    result = parsed
                    result.setdefault("duration", 60)
            except Exception:
                pass

    disposition = result["disposition"]
    execute(
        """
        update calls set status = 'done', disposition = %s, transcript = %s, ai_summary = %s,
          duration_seconds = %s, started_at = now(), ended_at = now()
        where id = %s and org_id = %s
        """,
        (disposition, jsonb(result["transcript"]), result["summary"], result.get("duration", 60), call["id"], org_id),
    )
    execute("update contacts set last_contacted_at = now() where id = %s", (contact["id"],))
    if disposition == "dnc":
        execute("update contacts set dnc = true where id = %s", (contact["id"],))
    if disposition == "callback":
        execute(
            "insert into tasks (org_id, deal_id, title, due_date, assigned_user_id, source) values (%s, %s, %s, current_date, %s, 'ai')",
            (org_id, call.get("deal_id"), f"Callback requested: {contact.get('first_name')} {contact.get('last_name')}", user_id),
        )
    if disposition == "interested" and call.get("deal_id"):
        execute(
            "update deals set next_action = 'Send written offer, seller engaged by AI caller', next_action_due = current_date + 1 where id = %s and org_id = %s",
            (call["deal_id"], org_id),
        )
    log_activity(
        org_id, "ai_action",
        f"AI call: {contact.get('first_name')} {contact.get('last_name')} ({disposition}). {result['summary']}",
        deal_id=call.get("deal_id"), contact_id=contact.get("id"), created_by=user_id,
    )
    return {"ok": True, "disposition": disposition, "summary": result["summary"], "transcript": result["transcript"]}
