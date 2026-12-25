"""Telephony: the live Twilio integration with a mock that runs without it.

Live path activates when TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and
TWILIO_FROM_NUMBER are set and TELEPHONY_MOCK=false:

  send_sms       real SMS through the Twilio API, delivery status via webhook
  place_call     outbound call; AI mode points the call at the AI TwiML loop
  validate_sig   Twilio webhook signature verification

Inbound SMS, call status, and the AI voice conversation land on
/api/webhooks/twilio/* (routes/webhooks.py).

Compliance is not optional: DNC contacts are excluded from every queue, a
dnc disposition writes back as a hard stop, STOP replies set DNC
automatically, and the AI caller refuses to run outside calling hours.
Before sending SMS at volume in the US, register an A2P 10DLC campaign in
the Twilio console; that is a carrier requirement, not a code path.
"""
import hashlib
import os
import random
from typing import Any

from ..config import get_settings


def telephony_settings() -> dict[str, Any]:
    return {
        "account_sid": os.environ.get("TWILIO_ACCOUNT_SID", ""),
        "auth_token": os.environ.get("TWILIO_AUTH_TOKEN", ""),
        "from_number": os.environ.get("TWILIO_FROM_NUMBER", ""),
        "mock": os.environ.get("TELEPHONY_MOCK", "true").lower() != "false",
        "base_url": os.environ.get("APP_BASE_URL", "").rstrip("/"),
    }


def is_mock() -> bool:
    s = telephony_settings()
    return s["mock"] or not (s["account_sid"] and s["auth_token"] and s["from_number"])


def _client():
    from twilio.rest import Client
    s = telephony_settings()
    return Client(s["account_sid"], s["auth_token"])


class TwilioConnector:
    """All carrier traffic goes through here, live or mock."""

    def send_sms(self, to: str, body: str) -> dict[str, Any]:
        if is_mock():
            sid = "SM" + hashlib.sha256(f"{to}{body}".encode()).hexdigest()[:16]
            return {"sid": sid, "status": "sent", "mock": True}
        s = telephony_settings()
        kwargs: dict[str, Any] = {"to": to, "from_": s["from_number"], "body": body}
        if s["base_url"]:
            kwargs["status_callback"] = f"{s['base_url']}/api/webhooks/twilio/status"
        msg = _client().messages.create(**kwargs)
        return {"sid": msg.sid, "status": msg.status or "queued", "mock": False}

    def place_call(self, to: str, ai_call_id: str | None = None) -> dict[str, Any]:
        """Outbound call. With ai_call_id, Twilio fetches TwiML from our AI
        conversation loop and the AI runs the call; without it, this is a
        click-to-call leg for a human agent."""
        if is_mock():
            sid = "CA" + hashlib.sha256(to.encode()).hexdigest()[:16]
            return {"sid": sid, "status": "initiated", "mock": True}
        s = telephony_settings()
        if not s["base_url"]:
            raise RuntimeError("Set APP_BASE_URL so Twilio can reach the webhook endpoints.")
        url = (
            f"{s['base_url']}/api/webhooks/twilio/voice/ai?call_id={ai_call_id}"
            if ai_call_id else
            f"{s['base_url']}/api/webhooks/twilio/voice/bridge"
        )
        call = _client().calls.create(
            to=to,
            from_=s["from_number"],
            url=url,
            status_callback=f"{s['base_url']}/api/webhooks/twilio/status",
            status_callback_event=["completed", "no-answer", "busy", "failed"],
        )
        return {"sid": call.sid, "status": call.status or "queued", "mock": False}

    def send_whatsapp(self, to: str, body: str, from_number: str) -> dict[str, Any]:
        if is_mock():
            sid = "SM" + hashlib.sha256(f"{to}{body}".encode()).hexdigest()[:16]
            return {"sid": sid, "status": "sent", "mock": True}
        s = telephony_settings()
        kwargs: dict[str, Any] = {"to": to, "from_": from_number, "body": body}
        if s["base_url"]:
            kwargs["status_callback"] = f"{s['base_url']}/api/webhooks/twilio/status"
        msg = _client().messages.create(**kwargs)
        return {"sid": msg.sid, "status": msg.status or "queued", "mock": False}

    def place_executive_call(self, to: str, org_id: str, escalation_id: str | None = None) -> dict[str, Any]:
        if is_mock():
            sid = "CA" + hashlib.sha256(f"exec{to}".encode()).hexdigest()[:16]
            return {"sid": sid, "status": "initiated", "mock": True}
        s = telephony_settings()
        if not s["base_url"]:
            raise RuntimeError("Set APP_BASE_URL so Twilio can reach the executive voice webhook.")
        url = f"{s['base_url']}/api/webhooks/twilio/voice/executive?org_id={org_id}"
        if escalation_id:
            url += f"&escalation_id={escalation_id}"
        call = _client().calls.create(
            to=to,
            from_=s["from_number"],
            url=url,
            status_callback=f"{s['base_url']}/api/webhooks/twilio/status",
            status_callback_event=["completed", "no-answer", "busy", "failed"],
        )
        return {"sid": call.sid, "status": call.status or "queued", "mock": False}


def validate_signature(url: str, params: dict, signature: str) -> bool:
    """Twilio webhook authenticity. In mock mode webhooks are trusted only in
    development; production requires a valid signature."""
    if is_mock():
        return get_settings().app_env != "production"
    from twilio.request_validator import RequestValidator
    return RequestValidator(telephony_settings()["auth_token"]).validate(url, params, signature)


def mock_inbound_reply(contact_first: str, outbound_body: str) -> str | None:
    """In mock mode, some outbound texts get a simulated reply so the thread
    UI and the follow-up loop can be exercised before Twilio is wired."""
    rng = random.Random(int(hashlib.sha256(outbound_body.encode()).hexdigest()[:8], 16))
    if rng.random() < 0.4:
        return None
    return rng.choice([
        "Who is this?",
        "How much are you offering?",
        "Not interested, take me off your list.",
        "Maybe. Call me after 6.",
        f"This is {contact_first}. What's this about?",
        "Send me the details.",
    ])
