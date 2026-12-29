"""Inbound webhooks: Twilio (SMS, call status, AI voice loop), Stripe, and Whop.

These endpoints are unauthenticated by design and verified by provider
signatures instead. Twilio requests carry X-Twilio-Signature; Stripe events
carry Stripe-Signature; Whop events carry Standard Webhooks headers or
x-whop-signature. Invalid signatures are rejected.
"""
import json
import logging
import re

from fastapi import APIRouter, Request, Response, HTTPException

from ..config import get_settings
from ..db import q1, execute, log_activity, jsonb
from ..services.telephony import validate_signature, telephony_settings
from ..services.anthropic_client import complete, ai_available

log = logging.getLogger("dealflow.webhooks")

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])

STOP_WORDS = {"stop", "stopall", "unsubscribe", "cancel", "end", "quit"}


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def _org_from_twilio_destination(to_number: str, messaging_service_sid: str) -> str | None:
    """Resolve the workspace from the Twilio destination, never a global contact lookup."""
    to_digits = _digits(to_number)
    if messaging_service_sid:
        row = q1(
            "select org_id from org_telephony where messaging_service_sid = %s",
            (messaging_service_sid,),
        )
        if row:
            return str(row["org_id"])
    if to_digits:
        row = q1(
            """
            select org_id from org_telephony
            where regexp_replace(coalesce(phone_e164, ''), '\\D', '', 'g') like %s
            limit 1
            """,
            (f"%{to_digits[-10:]}",),
        )
        if row:
            return str(row["org_id"])
        from ..db import q
        from ..services.connector_engine import load_credentials
        matches = []
        rows = q("select org_id from connections where provider = 'twilio' and status = 'connected'")
        for item in rows:
            payload = load_credentials(str(item["org_id"]), "twilio") or {}
            stored = _digits(str(payload.get("from_number") or payload.get("phone") or ""))
            msid = str(payload.get("messaging_service_sid") or "")
            if stored and to_digits and stored[-10:] == to_digits[-10:]:
                matches.append(str(item["org_id"]))
            elif messaging_service_sid and msid and msid == messaging_service_sid:
                matches.append(str(item["org_id"]))
        if len(set(matches)) == 1:
            return matches[0]
        host_from = _digits(telephony_settings().get("from_number") or "")
        if host_from and to_digits and host_from[-10:] == to_digits[-10:] and len(rows) == 1:
            return str(rows[0]["org_id"])
    log.info("unmatched Twilio destination to=%s messaging_service=%s", to_number, messaging_service_sid)
    return None


async def _twilio_form(request: Request) -> dict:
    form = dict(await request.form())
    url = str(request.url)
    sig = request.headers.get("X-Twilio-Signature", "")
    if not validate_signature(url, form, sig):
        raise HTTPException(403, "Invalid Twilio signature")
    return form


# Inbound SMS -------------------------------------------------------------------

@router.post("/twilio/sms")
async def inbound_sms(request: Request):
    form = await _twilio_form(request)
    from_number = form.get("From", "")
    to_number = form.get("To", "")
    messaging_sid = form.get("MessagingServiceSid", "")
    body = (form.get("Body") or "").strip()
    org_id = _org_from_twilio_destination(to_number, messaging_sid)
    if not org_id:
        log.info("inbound sms rejected: destination number is not mapped to a workspace")
        return Response(content="<Response/>", media_type="text/xml")
    channel = "whatsapp" if str(from_number).startswith("whatsapp:") or str(to_number).startswith("whatsapp:") else "sms"
    from ..services.inbound import handle_inbound_command, is_owner_address
    if is_owner_address(org_id, channel, from_number):
        result = handle_inbound_command(org_id, channel, from_number, body)
        safe = (result.get("reply") or "").replace("&", "and").replace("<", "").replace(">", "")
        return Response(content=f"<Response><Message>{safe}</Message></Response>", media_type="text/xml")
    digits = re.sub(r"\D", "", from_number)[-10:]
    contact = q1(
        """
        select * from contacts
        where org_id = %s and regexp_replace(coalesce(phone, ''), '\\D', '', 'g') like %s
        order by created_at limit 1
        """,
        (org_id, f"%{digits}"),
    )
    if not contact:
        log.info("inbound sms from unknown number for org %s", org_id)
        return Response(content="<Response/>", media_type="text/xml")
    deal = q1(
        "select id from deals where primary_contact_id = %s and org_id = %s and status = 'active' order by updated_at desc limit 1",
        (contact["id"], org_id),
    )
    execute(
        "insert into messages (org_id, contact_id, deal_id, direction, body, status, provider_sid) values (%s, %s, %s, 'inbound', %s, 'received', %s)",
        (org_id, contact["id"], deal["id"] if deal else None, body, form.get("MessageSid")),
    )
    if body.lower() in STOP_WORDS:
        execute("update contacts set dnc = true where id = %s", (contact["id"],))
        log_activity(org_id, "sms", f"STOP received from {contact['first_name']} {contact['last_name']}. DNC set.", contact_id=contact["id"])
    else:
        log_activity(org_id, "sms", f"Reply received: {body[:120]}", deal_id=deal["id"] if deal else None, contact_id=contact["id"])
    return Response(content="<Response/>", media_type="text/xml")


# Delivery and call status ------------------------------------------------------

@router.post("/twilio/status")
async def twilio_status(request: Request):
    form = await _twilio_form(request)
    sid = form.get("MessageSid") or form.get("CallSid")
    if form.get("MessageSid"):
        execute("update messages set status = %s where provider_sid = %s", (form.get("MessageStatus", "sent"), sid))
    elif form.get("CallSid"):
        status = form.get("CallStatus", "")
        duration = form.get("CallDuration")
        call = q1("select * from calls where provider_sid = %s limit 1", (sid,))
        if call and status in ("completed", "no-answer", "busy", "failed"):
            disposition = call.get("disposition") or {"no-answer": "no_answer", "busy": "busy", "failed": "no_answer"}.get(status)
            execute(
                "update calls set status = 'done', duration_seconds = coalesce(%s, duration_seconds), disposition = coalesce(disposition, %s), ended_at = now() where id = %s",
                (int(duration) if duration else None, disposition, call["id"]),
            )
    return Response(content="", status_code=204)


# The AI voice loop -------------------------------------------------------------
# Twilio hits this URL when the AI-mode call connects, then again after each
# Gather with the caller's speech. Turn-based: speech in, Claude turn out.

def _twiml(inner: str) -> Response:
    return Response(content=f'<?xml version="1.0" encoding="UTF-8"?><Response>{inner}</Response>', media_type="text/xml")


def _say(text: str) -> str:
    safe = text.replace("&", "and").replace("<", "").replace(">", "")
    return f'<Say voice="Polly.Matthew-Neural">{safe}</Say>'


@router.api_route("/twilio/voice/ai", methods=["GET", "POST"])
async def voice_ai(request: Request, call_id: str):
    form = await _twilio_form(request) if request.method == "POST" else {}
    call = q1("select * from calls where id = %s", (call_id,))
    if not call:
        return _twiml(_say("This call is not configured. Goodbye.") + "<Hangup/>")
    if call.get("status") == "done":
        return _twiml(_say("This call is complete. Goodbye.") + "<Hangup/>")
    session = q1("select * from call_sessions where id = %s", (call["session_id"],)) if call.get("session_id") else None
    contact = q1("select * from contacts where id = %s", (call["contact_id"],)) or {}
    org = q1("select name from organizations where id = %s", (call["org_id"],)) or {}
    script = (session or {}).get("script") or "We buy property directly for cash and cover the costs."
    transcript = call.get("transcript") or []
    speech = (form.get("SpeechResult") or "").strip()
    gather = f'<Gather input="speech" action="{telephony_settings()["base_url"]}/api/webhooks/twilio/voice/ai?call_id={call_id}" method="POST" speechTimeout="auto">'

    if not speech and not transcript:
        first_line = script.split(chr(10))[0][:250]
        for field, value in (
            ("{first_name}", contact.get("first_name") or "there"),
            ("{caller}", "the assistant"),
            ("{org}", org.get("name", "our office")),
            ("{county}", "your county"),
        ):
            first_line = first_line.replace(field, value)
        opening = f"{first_line} Is that something you would consider?"
        transcript = [{"speaker": "ai", "text": opening}]
        execute("update calls set transcript = %s, status = 'in_progress' where id = %s", (jsonb(transcript), call_id))
        return _twiml(gather + _say(opening) + "</Gather>" + _say("Thank you for your time. Goodbye."))

    if speech:
        transcript.append({"speaker": "contact", "text": speech})
    lowered = speech.lower()
    if any(w in lowered for w in ("stop calling", "do not call", "don't call", "remove me")):
        execute("update contacts set dnc = true where id = %s", (contact.get("id"),))
        execute("update calls set transcript = %s, disposition = 'dnc', status = 'done', ended_at = now() where id = %s", (jsonb(transcript), call_id))
        log_activity(str(call["org_id"]), "ai_action", "AI call: contact requested no further calls. DNC set.", contact_id=contact.get("id"))
        return _twiml(_say("Understood. You will not hear from us again. Goodbye.") + "<Hangup/>")

    reply, done, disposition = _ai_turn(str(call["org_id"]), str(session["user_id"]) if session else str(call["org_id"]), script, contact, transcript)
    transcript.append({"speaker": "ai", "text": reply})
    if done:
        execute(
            "update calls set transcript = %s, disposition = %s, ai_summary = %s, status = 'done', ended_at = now() where id = %s",
            (jsonb(transcript), disposition, f"AI call ended: {disposition}.", call_id),
        )
        log_activity(str(call["org_id"]), "ai_action", f"AI call completed ({disposition}) with {contact.get('first_name', '')} {contact.get('last_name', '')}", contact_id=contact.get("id"))
        return _twiml(_say(reply) + "<Hangup/>")
    execute("update calls set transcript = %s where id = %s", (jsonb(transcript), call_id))
    return _twiml(gather + _say(reply) + "</Gather>" + _say("Thank you for your time. Goodbye."))


def _ai_turn(org_id: str, user_id: str, script: str, contact: dict, transcript: list) -> tuple[str, bool, str]:
    """One conversational turn. Returns (reply, end_call, disposition)."""
    lowered = " ".join(t["text"].lower() for t in transcript if t["speaker"] == "contact")
    if ai_available():
        result = complete(
            org_id, user_id,
            system=(
                "You are a polite outbound calling assistant for a real estate buyer, on a LIVE phone call. "
                "Follow the script's intent, stay honest, take no for an answer immediately, never pressure. "
                "Reply with ONE short spoken sentence or two, plain text, no formatting, no em dashes. "
                "If the conversation has reached a natural end (clear no, clear yes with next step agreed, or a callback time), "
                "end your reply with exactly one tag: [END:not_interested] [END:interested] [END:callback] or nothing to continue. "
                f"Script: {script[:500]}"
            ),
            messages=[{"role": "user", "content": f"Transcript so far: {transcript[-8:]}. The contact just spoke. Respond."}],
            tier="drafting",
            max_tokens=200,
        )
        text = result["text"]
        if text:
            for tag, disp in (("[END:not_interested]", "not_interested"), ("[END:interested]", "interested"), ("[END:callback]", "callback")):
                if tag in text:
                    return text.replace(tag, "").strip(), True, disp
            return text.strip(), False, "completed"
    # Scripted fallback keeps the loop functional without a key.
    if any(w in lowered for w in ("not interested", "no thanks", "no thank")):
        return "Completely understood, thank you for the time. If anything changes, the offer stands. Goodbye.", True, "not_interested"
    if any(w in lowered for w in ("yes", "sure", "maybe", "how much", "interested", "send")):
        return "Great. We will put the offer in writing and send it over today. Thank you, and talk soon.", True, "interested"
    if any(w in lowered for w in ("call me", "later", "tonight", "tomorrow", "busy")):
        return "No problem at all. We will call back at a better time. Thank you.", True, "callback"
    return "Fair enough. The short version: we make firm cash offers and cover all costs. Would you want the number in writing?", False, "completed"


@router.api_route("/twilio/voice/bridge", methods=["GET", "POST"])
async def voice_bridge(request: Request):
    """Click-to-call leg for a human agent: greets, then holds the line."""
    if request.method == "POST":
        await _twilio_form(request)
    return _twiml(_say("Connecting your DealFlow call.") + '<Pause length="1"/>')


@router.api_route("/twilio/voice/executive", methods=["GET", "POST"])
async def voice_executive(request: Request, org_id: str, escalation_id: str | None = None):
    form = await _twilio_form(request) if request.method == "POST" else {}
    from ..services.executive_voice import handle_voice_decision, spoken_brief
    from ..services.proactivity import preview_brief
    brief = preview_brief(org_id, None)
    spoken = spoken_brief(brief.get("brief") or brief)
    digits = form.get("Digits")
    speech = form.get("SpeechResult")
    if digits or speech:
        result = handle_voice_decision(org_id, digits, speech, escalation_id or (brief.get("id") and str(brief.get("id"))))
        if result.get("ok"):
            return _twiml(_say(f"Recorded {result['decision']}. Goodbye.") + "<Hangup/>")
        spoken = result.get("prompt") or spoken
    action = f"{telephony_settings()['base_url']}/api/webhooks/twilio/voice/executive?org_id={org_id}"
    if escalation_id:
        action += f"&escalation_id={escalation_id}"
    gather = f'<Gather input="dtmf speech" numDigits="1" action="{action}" method="POST" speechTimeout="auto">'
    return _twiml(gather + _say(spoken) + "</Gather>" + _say("No decision was recorded. Goodbye.") + "<Hangup/>")


def _meta_whatsapp_verify_token() -> str:
    """Return the dedicated Meta verify token. Never fall back to APP_SECRET."""
    import os
    return (
        os.environ.get("META_WHATSAPP_VERIFY_TOKEN")
        or get_settings().meta_whatsapp_verify_token
        or ""
    ).strip()


@router.get("/meta/whatsapp")
async def meta_whatsapp_verify(request: Request):
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")
    expected = _meta_whatsapp_verify_token()
    if not expected:
        raise HTTPException(503, "META_WHATSAPP_VERIFY_TOKEN is not configured")
    if mode == "subscribe" and token == expected and challenge:
        return Response(content=challenge, media_type="text/plain")
    raise HTTPException(403, "WhatsApp webhook verification failed")


@router.post("/meta/whatsapp")
async def meta_whatsapp_inbound(request: Request):
    import os
    from ..services.channels import verify_meta_signature
    from ..services.inbound import handle_inbound_command
    payload = await request.body()
    secret = os.environ.get("META_APP_SECRET") or ""
    header = request.headers.get("X-Hub-Signature-256", "")
    if secret and not verify_meta_signature(secret, payload, header):
        raise HTTPException(403, "Invalid Meta WhatsApp signature")
    if not secret:
        raise HTTPException(503, "META_APP_SECRET is not configured")
    body = json.loads(payload.decode("utf-8") or "{}")
    for entry in body.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            phone_id = ((value.get("metadata") or {}).get("phone_number_id"))
            for message in value.get("messages") or []:
                text = ((message.get("text") or {}).get("body")) or ""
                from_number = message.get("from") or ""
                org = q1(
                    "select org_id from proactive_settings where owner_whatsapp like %s limit 1",
                    (f"%{from_number[-10:]}",),
                )
                if not org and phone_id:
                    org = q1("select org_id from org_telephony limit 1")
                if org:
                    handle_inbound_command(str(org["org_id"]), "whatsapp", from_number, text)
    return {"received": True}


@router.post("/imessage")
async def imessage_inbound(request: Request):
    import os
    from ..services.inbound import handle_inbound_command
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    expected = os.environ.get("IMESSAGE_BRIDGE_TOKEN") or ""
    if not expected:
        raise HTTPException(503, "iMessage bridge is not configured")
    if token != expected:
        raise HTTPException(403, "Invalid iMessage bridge token")
    body = await request.json()
    from_number = body.get("from") or body.get("number") or ""
    text = body.get("body") or body.get("text") or ""
    org = q1(
        "select org_id from proactive_settings where owner_imessage like %s or owner_phone like %s limit 1",
        (f"%{str(from_number)[-10:]}", f"%{str(from_number)[-10:]}"),
    )
    if not org:
        return {"ok": False, "detail": "No workspace matched the sender."}
    return handle_inbound_command(str(org["org_id"]), "imessage", from_number, text)


# Stripe ------------------------------------------------------------------------

@router.post("/stripe")
async def stripe_webhook(request: Request):
    s = get_settings()
    payload = await request.body()
    sig = request.headers.get("Stripe-Signature", "")
    if not s.stripe_webhook_secret:
        raise HTTPException(503, "Stripe webhook secret not configured")
    import stripe as stripe_sdk
    try:
        event = stripe_sdk.Webhook.construct_event(payload, sig, s.stripe_webhook_secret)
    except Exception:
        raise HTTPException(400, "Invalid Stripe signature")
    obj = event["data"]["object"]
    if event["type"] == "checkout.session.completed":
        metadata = obj.get("metadata") or {}
        if metadata.get("membership") == "flagship_1000":
            from ..services.membership_provision import provision_membership_from_checkout
            provision_membership_from_checkout(obj, event_id=event.get("id"))
        else:
            org_id = metadata.get("org_id")
            if org_id:
                execute(
                    "update organizations set plan = 'pro', stripe_customer_id = %s, stripe_subscription_id = %s where id = %s",
                    (obj.get("customer"), obj.get("subscription"), org_id),
                )
                log_activity(org_id, "automation", "Subscription activated: pro plan")
    elif event["type"] in ("customer.subscription.deleted", "customer.subscription.paused"):
        org = q1("select id from organizations where stripe_subscription_id = %s", (obj.get("id"),))
        if org:
            execute("update organizations set plan = 'founder' where id = %s", (org["id"],))
            log_activity(str(org["id"]), "automation", "Subscription ended, plan reverted to founder")
    return {"received": True}


# Whop --------------------------------------------------------------------------

@router.post("/whop")
async def whop_webhook(request: Request):
    s = get_settings()
    payload = await request.body()
    if not s.whop_webhook_secret:
        raise HTTPException(503, "Whop webhook secret not configured")
    from ..services.whop_webhooks import (
        PROVISION_EVENTS,
        event_type,
        extract_membership_event,
        verify_whop_signature,
    )
    headers = {k: v for k, v in request.headers.items()}
    if not verify_whop_signature(s.whop_webhook_secret, payload, headers):
        raise HTTPException(401, "Invalid Whop signature")
    try:
        event = json.loads(payload.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        raise HTTPException(400, "Invalid Whop payload")
    kind = event_type(event)
    if kind in PROVISION_EVENTS:
        extracted = extract_membership_event(event)
        from ..services.membership_provision import provision_membership_workspace
        provision_membership_workspace(
            email=extracted["email"],
            full_name=extracted.get("name") or None,
            application_id=extracted.get("application_id"),
            session_id=extracted.get("session_id"),
            customer_id=extracted.get("customer_id") or None,
            subscription_id=extracted.get("membership_id") or None,
            event_id=str(event.get("id") or request.headers.get("webhook-id") or "") or None,
            event_type=kind,
            company=(extracted.get("metadata") or {}).get("company"),
        )
    return {"received": True}
