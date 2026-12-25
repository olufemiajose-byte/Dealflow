"""iMessage bridge adapter for Sendblue / LinQ / BlueBubbles style APIs."""
from __future__ import annotations

import os

import httpx

from .security import assert_outbound_https_url


def imessage_configured() -> bool:
    return bool(os.environ.get("IMESSAGE_BRIDGE_URL") and os.environ.get("IMESSAGE_BRIDGE_TOKEN"))


def send_imessage(to: str, body: str) -> dict:
    if not imessage_configured():
        return {
            "ok": False,
            "status": "not_configured",
            "missing_env": [name for name in ("IMESSAGE_BRIDGE_URL", "IMESSAGE_BRIDGE_TOKEN") if not os.environ.get(name)],
            "detail": "iMessage bridge is not configured. DealFlow will not simulate a blue-bubble send.",
        }
    url = assert_outbound_https_url(os.environ["IMESSAGE_BRIDGE_URL"].rstrip("/") + "/send")
    with httpx.Client(timeout=10.0) as client:
        res = client.post(
            url,
            headers={"Authorization": f"Bearer {os.environ['IMESSAGE_BRIDGE_TOKEN']}"},
            json={"to": to, "body": body, "channel": "imessage"},
        )
    return {
        "ok": res.status_code < 300,
        "status": "sent" if res.status_code < 300 else "failed",
        "http_status": res.status_code,
        "provider": "imessage_bridge",
    }
