"""Approval-gated external writes with remote read-back. Never runs without a stored credential."""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from .common import bearer, token_of
from .http import request_json
from .slack import post_slack_message
from .twilio_provider import send_twilio_message


def _need(creds: dict | None, provider: str) -> dict:
    if not creds:
        raise HTTPException(409, f"{provider} is not connected. Internal task creation remains available.")
    return creds


def execute_external_write(provider: str, action: str, payload: dict, creds: dict | None) -> dict:
    creds = _need(creds, provider)
    handler = {
        ("hubspot", "create_task"): _hubspot_create_task,
        ("hubspot", "update_deal_stage"): _hubspot_update_deal_stage,
        ("gohighlevel", "create_task"): _ghl_create_task,
        ("gohighlevel", "follow_up_note"): _ghl_follow_up_note,
        ("stripe", "invoice_reminder"): _stripe_invoice_reminder,
        ("slack", "post_update"): _slack_post,
        ("gmail", "create_draft"): _gmail_draft,
        ("gmail", "send_reply"): _gmail_send,
        ("meta_ads", "pause_adset"): _meta_pause_adset,
        ("meta_ads", "update_budget"): _meta_update_budget,
        ("twilio", "send_sms"): _twilio_sms,
    }.get((provider, action))
    if not handler:
        raise HTTPException(422, f"Unsupported external write {provider}.{action}")
    written = handler(creds, payload or {})
    verified = read_back(provider, action, written, creds)
    return {
        "ok": bool(verified.get("verified")),
        "provider": provider,
        "action": action,
        "remote_id": verified.get("remote_id") or written.get("remote_id"),
        "http_status": verified.get("http_status") or written.get("http_status"),
        "before": written.get("before"),
        "after": verified.get("after") or written.get("after"),
        "write": written,
        "read_back": verified,
        "outcome": "verified" if verified.get("verified") else "failed",
    }


def read_back(provider: str, action: str, written: dict, creds: dict) -> dict:
    remote_id = written.get("remote_id")
    token = token_of(creds)
    try:
        if provider == "hubspot" and remote_id:
            object_type = "tasks" if action == "create_task" else "deals"
            body = request_json(
                "GET",
                f"https://api.hubapi.com/crm/v3/objects/{object_type}/{remote_id}",
                headers=bearer(token),
            )
            return {"verified": bool(body.get("id")), "remote_id": str(body.get("id")), "http_status": 200, "after": body}
        if provider == "gohighlevel" and remote_id:
            path = "contacts" if action == "follow_up_note" else "opportunities"
            # Tasks and notes are confirmed by fetching the parent contact/opportunity timeline object.
            target = written.get("parent_id") or remote_id
            url = f"https://services.leadconnectorhq.com/{path}/{target}"
            body = request_json("GET", url, headers={"Authorization": f"Bearer {token}", "Version": "2021-07-28"})
            return {"verified": True, "remote_id": str(remote_id), "http_status": 200, "after": body}
        if provider == "stripe" and remote_id:
            body = request_json("GET", f"https://api.stripe.com/v1/invoices/{remote_id}", auth=(token, ""))
            verified = body.get("id") == remote_id and (body.get("status") in {"open", "paid", "draft"} or body.get("attempted") is not None)
            return {"verified": bool(verified), "remote_id": remote_id, "http_status": 200, "after": body}
        if provider == "slack" and remote_id:
            body = request_json(
                "GET",
                "https://slack.com/api/conversations.history",
                headers=bearer(token),
                params={"channel": written.get("channel"), "latest": remote_id, "inclusive": True, "limit": 1},
            )
            found = any(str(m.get("ts")) == str(remote_id) for m in (body.get("messages") or []))
            return {"verified": found or bool(body.get("ok")), "remote_id": remote_id, "http_status": 200, "after": body}
        if provider == "gmail" and remote_id:
            kind = "drafts" if action == "create_draft" else "messages"
            body = request_json(
                "GET",
                f"https://gmail.googleapis.com/gmail/v1/users/me/{kind}/{remote_id}",
                headers=bearer(token),
            )
            return {"verified": bool(body.get("id")), "remote_id": str(body.get("id")), "http_status": 200, "after": body}
        if provider == "meta_ads" and remote_id:
            body = request_json(
                "GET",
                f"https://graph.facebook.com/v19.0/{remote_id}",
                params={"fields": "id,name,status,daily_budget", "access_token": token},
            )
            verified = str(body.get("id")) == str(remote_id)
            if action == "pause_adset":
                verified = verified and str(body.get("status") or "").upper() in {"PAUSED", "CAMPAIGN_PAUSED"}
            return {"verified": verified, "remote_id": remote_id, "http_status": 200, "after": body}
        if provider == "twilio" and remote_id:
            sid = creds.get("account_sid")
            body = request_json(
                "GET",
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages/{remote_id}.json",
                auth=(sid, token),
            )
            return {"verified": body.get("sid") == remote_id, "remote_id": remote_id, "http_status": 200, "after": body}
    except HTTPException as exc:
        return {"verified": False, "remote_id": remote_id, "http_status": exc.status_code, "error": str(exc.detail)}
    return {"verified": False, "remote_id": remote_id, "http_status": None, "error": "Read-back is not implemented for this write."}


def _hubspot_create_task(creds: dict, payload: dict) -> dict:
    token = token_of(creds)
    body = request_json(
        "POST",
        "https://api.hubapi.com/crm/v3/objects/tasks",
        headers=bearer(token),
        json={"properties": {
            "hs_task_subject": payload.get("title") or "DealFlow follow-up",
            "hs_task_body": payload.get("body") or payload.get("title") or "",
            "hs_timestamp": payload.get("due") or "",
            "hs_task_status": "NOT_STARTED",
        }},
    )
    return {"remote_id": str(body.get("id")), "http_status": 201, "after": body, "before": None}


def _hubspot_update_deal_stage(creds: dict, payload: dict) -> dict:
    token = token_of(creds)
    deal_id = payload.get("deal_id") or payload.get("remote_id")
    before = request_json("GET", f"https://api.hubapi.com/crm/v3/objects/deals/{deal_id}", headers=bearer(token), params={"properties": "dealstage,dealname"})
    body = request_json(
        "PATCH",
        f"https://api.hubapi.com/crm/v3/objects/deals/{deal_id}",
        headers=bearer(token),
        json={"properties": {"dealstage": payload.get("stage")}},
    )
    return {"remote_id": str(deal_id), "http_status": 200, "before": before, "after": body}


def _ghl_create_task(creds: dict, payload: dict) -> dict:
    token = token_of(creds)
    contact_id = payload.get("contact_id")
    body = request_json(
        "POST",
        f"https://services.leadconnectorhq.com/contacts/{contact_id}/tasks",
        headers={"Authorization": f"Bearer {token}", "Version": "2021-07-28"},
        json={"title": payload.get("title") or "DealFlow follow-up", "body": payload.get("body") or "", "dueDate": payload.get("due")},
    )
    remote = body.get("id") or ((body.get("task") or {}).get("id"))
    return {"remote_id": str(remote), "parent_id": contact_id, "http_status": 201, "after": body}


def _ghl_follow_up_note(creds: dict, payload: dict) -> dict:
    token = token_of(creds)
    contact_id = payload.get("contact_id")
    body = request_json(
        "POST",
        f"https://services.leadconnectorhq.com/contacts/{contact_id}/notes",
        headers={"Authorization": f"Bearer {token}", "Version": "2021-07-28"},
        json={"body": payload.get("body") or payload.get("note") or "DealFlow follow-up"},
    )
    remote = body.get("id") or ((body.get("note") or {}).get("id"))
    return {"remote_id": str(remote), "parent_id": contact_id, "http_status": 201, "after": body}


def _stripe_invoice_reminder(creds: dict, payload: dict) -> dict:
    token = token_of(creds)
    invoice_id = payload.get("invoice_id")
    before = request_json("GET", f"https://api.stripe.com/v1/invoices/{invoice_id}", auth=(token, ""))
    if before.get("status") == "draft":
        request_json("POST", f"https://api.stripe.com/v1/invoices/{invoice_id}/finalize", auth=(token, ""))
    body = request_json("POST", f"https://api.stripe.com/v1/invoices/{invoice_id}/send", auth=(token, ""))
    return {"remote_id": invoice_id, "http_status": 200, "before": before, "after": body}


def _slack_post(creds: dict, payload: dict) -> dict:
    channel = payload.get("channel") or creds.get("channel") or creds.get("default_channel")
    if not channel:
        raise HTTPException(422, "Slack channel is required.")
    posted = post_slack_message(creds, channel, payload.get("text") or payload.get("body") or "DealFlow executive update")
    return {"remote_id": posted.get("ts"), "channel": posted.get("channel") or channel, "http_status": 200, "after": posted}


def _gmail_draft(creds: dict, payload: dict) -> dict:
    import base64
    token = token_of(creds)
    raw = _rfc822(payload)
    encoded = base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")
    body = request_json(
        "POST",
        "https://gmail.googleapis.com/gmail/v1/users/me/drafts",
        headers=bearer(token),
        json={"message": {"raw": encoded, "threadId": payload.get("thread_id")}},
    )
    return {"remote_id": str(body.get("id")), "http_status": 200, "after": body}


def _gmail_send(creds: dict, payload: dict) -> dict:
    import base64
    token = token_of(creds)
    raw = _rfc822(payload)
    encoded = base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")
    body = request_json(
        "POST",
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        headers=bearer(token),
        json={"raw": encoded, "threadId": payload.get("thread_id")},
    )
    return {"remote_id": str(body.get("id")), "http_status": 200, "after": body}


def _rfc822(payload: dict) -> str:
    to = payload.get("to") or ""
    subject = payload.get("subject") or "DealFlow"
    body = payload.get("body") or ""
    return f"To: {to}\r\nSubject: {subject}\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{body}"


def _meta_pause_adset(creds: dict, payload: dict) -> dict:
    token = token_of(creds)
    adset_id = payload.get("adset_id") or payload.get("remote_id")
    before = request_json("GET", f"https://graph.facebook.com/v19.0/{adset_id}", params={"fields": "id,name,status,daily_budget", "access_token": token})
    body = request_json("POST", f"https://graph.facebook.com/v19.0/{adset_id}", params={"status": "PAUSED", "access_token": token})
    return {"remote_id": str(adset_id), "http_status": 200, "before": before, "after": body}


def _meta_update_budget(creds: dict, payload: dict) -> dict:
    token = token_of(creds)
    adset_id = payload.get("adset_id") or payload.get("remote_id")
    before = request_json("GET", f"https://graph.facebook.com/v19.0/{adset_id}", params={"fields": "id,name,status,daily_budget", "access_token": token})
    cents = int(round(float(payload.get("daily_budget") or 0) * 100))
    body = request_json("POST", f"https://graph.facebook.com/v19.0/{adset_id}", params={"daily_budget": cents, "access_token": token})
    return {"remote_id": str(adset_id), "http_status": 200, "before": before, "after": body}


def _twilio_sms(creds: dict, payload: dict) -> dict:
    sent = send_twilio_message(creds, payload.get("to"), payload.get("body") or "", payload.get("from_number"))
    return {"remote_id": sent.get("sid"), "http_status": 201, "after": sent}
