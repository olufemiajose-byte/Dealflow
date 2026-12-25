"""Slack: channels, thread metadata, and executive alert posting."""
from __future__ import annotations

from fastapi import HTTPException

from .common import bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

API = "https://slack.com/api"


def _slack(token: str, method: str, payload: dict | None = None, http: str = "GET") -> dict:
    if http == "GET":
        body = request_json("GET", f"{API}/{method}", headers=bearer(token), params=payload or {})
    else:
        body = request_json("POST", f"{API}/{method}", headers=bearer(token, {"Content-Type": "application/json; charset=utf-8"}), json=payload or {})
    if isinstance(body, dict) and body.get("ok") is False:
        raise HTTPException(502, f"Slack {method} failed: {body.get('error')}")
    return body


def fetch_slack_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    records: list[dict] = []
    cursor_token = None
    channels: list[dict] = []
    for _ in range(MAX_PAGES):
        params = {"limit": 200, "types": "public_channel,private_channel"}
        if cursor_token:
            params["cursor"] = cursor_token
        body = _slack(token, "conversations.list", params)
        channels.extend(body.get("channels") or [])
        cursor_token = ((body.get("response_metadata") or {}).get("next_cursor") or "") or None
        if not cursor_token:
            break
    for channel in channels:
        records.append(record("channel", channel.get("id"), {
            "name": channel.get("name"),
            "is_private": channel.get("is_private"),
            "num_members": channel.get("num_members"),
            "topic": ((channel.get("topic") or {}).get("value")),
        }))
        history = _slack(token, "conversations.history", {"channel": channel.get("id"), "limit": 50})
        for msg in history.get("messages") or []:
            records.append(record("message", f"{channel.get('id')}:{msg.get('ts')}", {
                "channel_id": channel.get("id"),
                "channel_name": channel.get("name"),
                "user": msg.get("user") or msg.get("bot_id"),
                "text": (msg.get("text") or "")[:500],
                "ts": msg.get("ts"),
                "thread_ts": msg.get("thread_ts"),
                "reply_count": msg.get("reply_count") or 0,
                "subtype": msg.get("subtype"),
            }))
            if msg.get("thread_ts") and msg.get("reply_count"):
                records.append(record("thread", f"thread:{channel.get('id')}:{msg.get('thread_ts')}", {
                    "channel_id": channel.get("id"),
                    "thread_ts": msg.get("thread_ts"),
                    "reply_count": msg.get("reply_count"),
                    "latest_reply": msg.get("latest_reply"),
                }))
    return records, next_cursor("slack", cursor, channels=len(channels))


def post_slack_message(creds: dict, channel: str, text: str) -> dict:
    token = token_of(creds)
    if not token:
        raise HTTPException(409, "Slack is not connected.")
    body = _slack(token, "chat.postMessage", {"channel": channel, "text": text}, http="POST")
    return {"ok": True, "channel": body.get("channel"), "ts": body.get("ts"), "message": body.get("message")}
