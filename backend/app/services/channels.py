"""Outbound WhatsApp, SMS, Slack, email, and iMessage delivery with honest status."""
from __future__ import annotations

import hashlib
import hmac
import os
import smtplib
from email.message import EmailMessage

import httpx

from .imessage import send_imessage
from .security import assert_outbound_https_url
from .telephony import TwilioConnector, is_mock, telephony_settings


def send_whatsapp(to: str, body: str, creds: dict | None = None) -> dict:
    creds = creds or {}
    meta_token = os.environ.get("META_WHATSAPP_TOKEN") or creds.get("whatsapp_token")
    phone_id = os.environ.get("META_WHATSAPP_PHONE_ID") or creds.get("whatsapp_phone_id")
    if meta_token and phone_id:
        url = f"https://graph.facebook.com/v19.0/{phone_id}/messages"
        with httpx.Client(timeout=10.0) as client:
            res = client.post(
                url,
                headers={"Authorization": f"Bearer {meta_token}"},
                json={"messaging_product": "whatsapp", "to": to.replace("whatsapp:", ""), "type": "text", "text": {"body": body}},
            )
        return {"ok": res.status_code < 300, "status": "sent" if res.status_code < 300 else "failed", "provider": "meta_whatsapp", "http_status": res.status_code}
    if is_mock() or not telephony_settings().get("from_number"):
        return {"ok": False, "status": "not_configured", "detail": "WhatsApp requires Meta Cloud API keys or live Twilio WhatsApp."}
    dest = to if str(to).startswith("whatsapp:") else f"whatsapp:{to}"
    sender = telephony_settings()["from_number"]
    if not str(sender).startswith("whatsapp:"):
        sender = f"whatsapp:{sender}"
    connector = TwilioConnector()
    result = connector.send_whatsapp(dest, body, sender)
    if result.get("mock"):
        return {"ok": False, "status": "not_configured", "detail": "Twilio mock is on. WhatsApp was not sent."}
    return {"ok": True, "status": result.get("status") or "queued", "provider": "twilio_whatsapp", "sid": result.get("sid")}


def send_sms(to: str, body: str) -> dict:
    if is_mock() or not telephony_settings().get("from_number"):
        return {"ok": False, "status": "not_configured", "detail": "Live Twilio SMS is not configured."}
    result = TwilioConnector().send_sms(to, body)
    if result.get("mock"):
        return {"ok": False, "status": "not_configured"}
    return {"ok": True, "status": result.get("status") or "queued", "sid": result.get("sid"), "provider": "twilio_sms"}


def send_slack(text: str, webhook_url: str | None = None, token: str | None = None, channel: str | None = None) -> dict:
    if token and channel:
        with httpx.Client(timeout=8.0) as client:
            res = client.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": f"Bearer {token}"},
                json={"channel": channel, "text": text},
            )
        body = res.json() if res.content else {}
        ok = bool(body.get("ok"))
        return {"ok": ok, "status": "sent" if ok else "failed", "provider": "slack_bot", "ts": body.get("ts")}
    if webhook_url:
        safe = assert_outbound_https_url(webhook_url)
        with httpx.Client(timeout=8.0) as client:
            res = client.post(safe, json={"text": text})
        return {"ok": res.status_code < 300, "status": "sent" if res.status_code < 300 else "failed", "provider": "slack_webhook", "http_status": res.status_code}
    return {"ok": False, "status": "not_configured", "detail": "Slack bot token or webhook URL is not configured."}


def send_email(to: str, subject: str, body: str) -> dict:
    if not to:
        return {"ok": False, "status": "not_configured", "detail": "Owner email is not set."}
    resend = os.environ.get("RESEND_API_KEY")
    sendgrid = os.environ.get("SENDGRID_API_KEY")
    from_addr = os.environ.get("EMAIL_FROM") or os.environ.get("SMTP_FROM") or "noreply@dealflow.local"
    if resend:
        with httpx.Client(timeout=10.0) as client:
            res = client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend}"},
                json={"from": from_addr, "to": [to], "subject": subject, "text": body},
            )
        return {"ok": res.status_code < 300, "status": "sent" if res.status_code < 300 else "failed", "provider": "resend", "http_status": res.status_code}
    if sendgrid:
        with httpx.Client(timeout=10.0) as client:
            res = client.post(
                "https://api.sendgrid.com/v3/mail/send",
                headers={"Authorization": f"Bearer {sendgrid}"},
                json={"personalizations": [{"to": [{"email": to}]}], "from": {"email": from_addr}, "subject": subject, "content": [{"type": "text/plain", "value": body}]},
            )
        return {"ok": res.status_code < 300, "status": "sent" if res.status_code < 300 else "failed", "provider": "sendgrid", "http_status": res.status_code}
    host = os.environ.get("SMTP_HOST")
    if host:
        msg = EmailMessage()
        msg["From"] = from_addr
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT") or 587), timeout=10) as smtp:
            if os.environ.get("SMTP_STARTTLS", "true").lower() != "false":
                smtp.starttls()
            if os.environ.get("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD") or "")
            smtp.send_message(msg)
        return {"ok": True, "status": "sent", "provider": "smtp"}
    webhook = os.environ.get("EMAIL_WEBHOOK_URL")
    if webhook:
        safe = assert_outbound_https_url(webhook)
        with httpx.Client(timeout=8.0) as client:
            res = client.post(safe, json={"to": to, "subject": subject, "body": body})
        return {"ok": res.status_code < 300, "status": "sent" if res.status_code < 300 else "failed", "provider": "email_webhook"}
    return {"ok": False, "status": "not_configured", "detail": "No SMTP, Resend, SendGrid, or email webhook is configured."}


def verify_meta_signature(app_secret: str, payload: bytes, header: str) -> bool:
    if not app_secret or not header:
        return False
    digest = hmac.new(app_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    provided = header.split("=", 1)[-1].strip()
    return hmac.compare_digest(digest, provided)


def send_imessage_or_status(to: str, body: str) -> dict:
    return send_imessage(to, body)
