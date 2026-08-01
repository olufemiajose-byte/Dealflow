"""Telephony connector slot: Twilio for voice and SMS.

Same pattern as DataTree: the live slot activates when TWILIO_ACCOUNT_SID,
TWILIO_AUTH_TOKEN, and TWILIO_FROM_NUMBER are set and TELEPHONY_MOCK is
false. Until then every operation runs in mock mode so the dialer, texting,
and the AI caller work end to end with nothing configured.

Compliance is not optional: DNC contacts are excluded from every queue, a
dnc disposition writes back to the contact record as a hard stop, and the
AI caller refuses to run outside calling hours.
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
    }


def is_mock() -> bool:
    s = telephony_settings()
    return s["mock"] or not (s["account_sid"] and s["auth_token"] and s["from_number"])


class TwilioConnector:
    """Live slot. Wire with the twilio SDK when credentials land; the call
    sites only use send_sms and place_call, so the swap is contained here."""

    def send_sms(self, to: str, body: str) -> dict[str, Any]:
        if is_mock():
            sid = "SM" + hashlib.sha256(f"{to}{body}".encode()).hexdigest()[:16]
            return {"sid": sid, "status": "sent", "mock": True}
        raise NotImplementedError(
            "Set TELEPHONY_MOCK=false with Twilio credentials and wire the twilio SDK here."
        )

    def place_call(self, to: str) -> dict[str, Any]:
        if is_mock():
            sid = "CA" + hashlib.sha256(to.encode()).hexdigest()[:16]
            return {"sid": sid, "status": "initiated", "mock": True}
        raise NotImplementedError(
            "Set TELEPHONY_MOCK=false with Twilio credentials and wire the twilio SDK here."
        )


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
