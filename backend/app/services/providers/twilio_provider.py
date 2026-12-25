"""Twilio: SMS, WhatsApp, and voice logs plus outbound dispatch helpers."""
from __future__ import annotations

from fastapi import HTTPException

from .common import as_float, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

PAGE_SIZE = 50


def _auth(creds: dict) -> tuple[str, str, str]:
    sid = str(creds.get("account_sid") or "")
    token = token_of(creds)
    if not sid or not token:
        raise HTTPException(409, "Twilio account_sid and auth token are required.")
    return sid, token, f"https://api.twilio.com/2010-04-01/Accounts/{sid}"


def _list(sid: str, token: str, url: str, key: str) -> list[dict]:
    rows: list[dict] = []
    next_url = url
    params = {"PageSize": PAGE_SIZE}
    for _ in range(MAX_PAGES):
        body = request_json("GET", next_url, auth=(sid, token), params=params)
        rows.extend(body.get(key) or [])
        nxt = body.get("next_page_uri")
        if not nxt:
            break
        next_url = "https://api.twilio.com" + nxt
        params = None
    return rows


def fetch_twilio_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    if not token_of(creds) or not creds.get("account_sid"):
        return [], cursor or {}
    sid, token, base = _auth(creds)
    records: list[dict] = []
    for item in _list(sid, token, f"{base}/Messages.json", "messages"):
        to_number = str(item.get("to") or "")
        kind = "whatsapp" if to_number.startswith("whatsapp:") or str(item.get("from") or "").startswith("whatsapp:") else "sms"
        records.append(record(kind, item.get("sid"), {
            "from": item.get("from"),
            "to": item.get("to"),
            "status": item.get("status"),
            "direction": item.get("direction"),
            "body": (item.get("body") or "")[:500],
            "date": item.get("date_sent") or item.get("date_created"),
            "error_code": item.get("error_code"),
            "price": as_float(item.get("price")),
        }))
    for item in _list(sid, token, f"{base}/Calls.json", "calls"):
        records.append(record("call", item.get("sid"), {
            "from": item.get("from"),
            "to": item.get("to"),
            "status": item.get("status"),
            "direction": item.get("direction"),
            "duration": as_float(item.get("duration")),
            "date": item.get("start_time") or item.get("date_created"),
        }))
    return records, next_cursor("twilio", cursor, messages=len(records))


def send_twilio_message(creds: dict, to: str, body: str, from_number: str | None = None) -> dict:
    sid, token, base = _auth(creds)
    sender = from_number or creds.get("from_number") or creds.get("phone")
    if not sender:
        raise HTTPException(409, "Twilio from_number is required for outbound dispatch.")
    payload = {"To": to, "From": sender, "Body": body}
    result = request_json("POST", f"{base}/Messages.json", auth=(sid, token), data=payload)
    return {"sid": result.get("sid"), "status": result.get("status"), "to": result.get("to")}
