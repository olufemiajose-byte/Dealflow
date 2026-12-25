"""Autonomous routines: overnight diagnostic, heartbeat, briefing, weekly review."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException

from ..db import execute, jsonb, q, q1
from .audit import record
from .investigation import run_investigation

DEFAULTS = [
    {
        "routine_key": "overnight_diagnostic",
        "title": "Overnight diagnostic",
        "schedule": "daily 02:00",
    },
    {
        "routine_key": "heartbeat",
        "title": "Heartbeat",
        "schedule": "twice daily 09:00 and 15:00",
    },
    {
        "routine_key": "morning_briefing",
        "title": "Morning executive briefing",
        "schedule": "daily 07:30",
    },
    {
        "routine_key": "midday_execution",
        "title": "Midday execution review",
        "schedule": "daily 12:30",
    },
    {
        "routine_key": "weekly_strategy",
        "title": "Weekly strategy review",
        "schedule": "Mondays 08:00",
    },
]

DEFAULT_ESCALATION = {
    "routine_findings": "in_app",
    "material_opportunities": ["sms", "whatsapp", "slack", "email"],
    "high_stakes": "voice",
}


def _channel_status(org_id: str) -> dict:
    rows = q("select provider, status from connections where org_id = %s", (org_id,))
    connected = {r["provider"] for r in rows if r["status"] == "connected"}
    return {
        "in_app": {"status": "available", "detail": "In-app delivery is always available."},
        "sms": {
            "status": "connected" if "twilio" in connected else "not_connected",
            "detail": "Twilio is connected." if "twilio" in connected else "Twilio is not connected. SMS cannot be sent.",
        },
        "whatsapp": {
            "status": "connected" if "twilio" in connected else "not_connected",
            "detail": "WhatsApp uses the Twilio connection." if "twilio" in connected else "Twilio is not connected. WhatsApp cannot be sent.",
        },
        "slack": {
            "status": "connected" if "slack" in connected else "not_connected",
            "detail": "Slack is connected." if "slack" in connected else "Slack is not connected. Slack alerts stay queued in-app.",
        },
        "email": {
            "status": "connected" if ({"gmail", "outlook"} & connected) else "not_connected",
            "detail": "Email is connected." if ({"gmail", "outlook"} & connected) else "Gmail and Outlook are not connected. Email alerts stay in-app.",
        },
        "voice": {
            "status": "connected" if "twilio" in connected else "not_connected",
            "detail": "Voice uses Twilio." if "twilio" in connected else "Twilio is not connected. Voice escalation cannot be placed.",
        },
        "imessage": {
            "status": "connected" if __import__("os").environ.get("IMESSAGE_BRIDGE_URL") and __import__("os").environ.get("IMESSAGE_BRIDGE_TOKEN") else "not_configured",
            "detail": "iMessage bridge is configured." if __import__("os").environ.get("IMESSAGE_BRIDGE_URL") else "iMessage bridge is not configured.",
        },
    }


def ensure_routines(org_id: str) -> list[dict]:
    for item in DEFAULTS:
        q1(
            """
            insert into autonomous_routines (org_id, routine_key, title, enabled, schedule, escalation)
            values (%s, %s, %s, true, %s, %s)
            on conflict (org_id, routine_key) do update set title = excluded.title, schedule = excluded.schedule
            returning id
            """,
            (org_id, item["routine_key"], item["title"], item["schedule"], jsonb(DEFAULT_ESCALATION)),
        )
    return list_routines(org_id)


def list_routines(org_id: str) -> list[dict]:
    rows = q("select * from autonomous_routines where org_id = %s order by title", (org_id,))
    channels = _channel_status(org_id)
    out = []
    for row in rows:
        item = dict(row)
        item["channel_status"] = channels
        out.append(item)
    return out


def update_routine(org_id: str, routine_key: str, patch: dict) -> dict:
    ensure_routines(org_id)
    row = q1("select * from autonomous_routines where org_id = %s and routine_key = %s", (org_id, routine_key))
    if not row:
        raise HTTPException(404, "Routine not found")
    enabled = row["enabled"] if patch.get("enabled") is None else bool(patch.get("enabled"))
    quiet_start = row["quiet_hours_start"] if patch.get("quiet_hours_start") is None else int(patch["quiet_hours_start"])
    quiet_end = row["quiet_hours_end"] if patch.get("quiet_hours_end") is None else int(patch["quiet_hours_end"])
    threshold = patch.get("threshold") if patch.get("threshold") is not None else row.get("threshold") or {}
    escalation = patch.get("escalation") if patch.get("escalation") is not None else row.get("escalation") or DEFAULT_ESCALATION
    timezone_name = patch.get("timezone") or row.get("timezone") or "America/New_York"
    execute(
        """
        update autonomous_routines
        set enabled = %s, quiet_hours_start = %s, quiet_hours_end = %s, threshold = %s,
            escalation = %s, timezone = %s
        where org_id = %s and routine_key = %s
        """,
        (enabled, quiet_start, quiet_end, jsonb(threshold), jsonb(escalation), timezone_name, org_id, routine_key),
    )
    return next(r for r in list_routines(org_id) if r["routine_key"] == routine_key)


def _in_quiet_hours(routine: dict, hour: int) -> bool:
    start = int(routine.get("quiet_hours_start") or 21)
    end = int(routine.get("quiet_hours_end") or 7)
    if start == end:
        return False
    if start > end:
        return hour >= start or hour < end
    return start <= hour < end


def run_routine(org_id: str, user_id: str | None, routine_key: str, force: bool = False) -> dict:
    ensure_routines(org_id)
    routine = q1("select * from autonomous_routines where org_id = %s and routine_key = %s", (org_id, routine_key))
    if not routine:
        raise HTTPException(404, "Routine not found")
    if not routine["enabled"] and not force:
        raise HTTPException(409, "This routine is disabled.")
    hour = datetime.now(timezone.utc).hour
    if _in_quiet_hours(routine, hour) and not force:
        result = {"skipped": True, "reason": "quiet_hours", "hour": hour}
        execute(
            "update autonomous_routines set last_run_at = now(), last_result = %s where id = %s",
            (jsonb(result), routine["id"]),
        )
        return {"routine": routine_key, **result}

    previous = routine.get("last_result") or {}
    investigation = run_investigation(
        org_id, user_id, prompt=routine["title"], trigger=f"routine:{routine_key}",
    )
    channels = _channel_status(org_id)
    delivered = ["in_app"]
    blocked = [name for name, meta in channels.items() if name != "in_app" and meta["status"] != "connected"]
    finding = investigation.get("finding")
    constraint = investigation.get("binding_constraint")
    impact = float(investigation.get("impact_high") or investigation.get("impact_low") or 0)
    material = constraint not in {None, "insufficient_operating_data", "monitor_conversion"} and impact > 0
    unchanged = bool(previous.get("finding") and previous.get("finding") == finding and not force)
    stayed_quiet = (not material) or unchanged
    result = {
        "investigation_id": str(investigation["id"]),
        "finding": finding,
        "outcome": "No material change — stayed quiet" if stayed_quiet else "Surfaced 1 finding",
        "stayed_quiet": stayed_quiet,
        "delivered": delivered,
        "blocked_channels": blocked,
        "channel_status": channels,
        "ran_at": datetime.now(timezone.utc).isoformat(),
    }
    execute(
        "update autonomous_routines set last_run_at = now(), last_result = %s where id = %s",
        (jsonb(result), routine["id"]),
    )
    record(org_id, user_id, "routine.ran", {"routine": routine_key, "investigation_id": str(investigation["id"])})
    return {"routine": routine_key, **result}
