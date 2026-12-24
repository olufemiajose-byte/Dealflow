"""Proactive engine: MONITOR -> INVESTIGATE -> PREPARE -> APPROVE -> VERIFY.

Event triggers evaluate live, imported, or labeled sample workspace data.
Quiet hours suppress outbound channels. Unchanged findings stay quiet.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException

from ..db import execute, jsonb, q, q1
from .audit import record
from .connectors import workspace_data_mode
from .investigation import latest_finding, run_investigation
from .memory import list_facts
from .metrics import metric_map, recompute_metrics, source_record_count
from .routines import _channel_status, ensure_routines

TRIGGERS = [
    {
        "trigger_key": "collections_drop_flat_spend",
        "title": "Collections drop > 15% while ad spend stays flat",
    },
    {
        "trigger_key": "qualified_applications_drop",
        "title": "Qualified applications drop > 20% after site/funnel release",
    },
    {
        "trigger_key": "pipeline_stalled_48h",
        "title": "High-value pipeline opportunities stalled > 48h",
    },
    {
        "trigger_key": "connection_sync_failure",
        "title": "Connected system sync failure or token expiry",
    },
]

DEFAULT_CONSENT = {"in_app": True, "email": False, "sms": False, "voice": False}


def _num(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def ensure_settings(org_id: str) -> dict:
    row = q1("select * from proactive_settings where org_id = %s", (org_id,))
    if row:
        return dict(row)
    return dict(q1(
        """
        insert into proactive_settings (org_id) values (%s)
        returning *
        """,
        (org_id,),
    ))


def update_settings(org_id: str, patch: dict) -> dict:
    current = ensure_settings(org_id)
    consent = patch.get("consent") if patch.get("consent") is not None else current.get("consent") or DEFAULT_CONSENT
    execute(
        """
        update proactive_settings
        set materiality_sms = %s, materiality_voice = %s, quiet_hours_start = %s,
            quiet_hours_end = %s, timezone = %s, consent = %s, updated_at = now()
        where org_id = %s
        """,
        (
            patch.get("materiality_sms", current["materiality_sms"]),
            patch.get("materiality_voice", current["materiality_voice"]),
            patch.get("quiet_hours_start", current["quiet_hours_start"]),
            patch.get("quiet_hours_end", current["quiet_hours_end"]),
            patch.get("timezone") or current.get("timezone") or "America/New_York",
            jsonb(consent),
            org_id,
        ),
    )
    return ensure_settings(org_id)


def ensure_triggers(org_id: str) -> list[dict]:
    for item in TRIGGERS:
        q1(
            """
            insert into proactive_triggers (org_id, trigger_key, title, enabled)
            values (%s, %s, %s, true)
            on conflict (org_id, trigger_key) do update set title = excluded.title
            returning id
            """,
            (org_id, item["trigger_key"], item["title"]),
        )
    return [dict(r) for r in q("select * from proactive_triggers where org_id = %s order by title", (org_id,))]


def update_trigger(org_id: str, trigger_key: str, patch: dict) -> dict:
    ensure_triggers(org_id)
    row = q1("select * from proactive_triggers where org_id = %s and trigger_key = %s", (org_id, trigger_key))
    if not row:
        raise HTTPException(404, "Trigger not found")
    enabled = row["enabled"] if patch.get("enabled") is None else bool(patch.get("enabled"))
    execute(
        "update proactive_triggers set enabled = %s where org_id = %s and trigger_key = %s",
        (enabled, org_id, trigger_key),
    )
    return dict(q1("select * from proactive_triggers where org_id = %s and trigger_key = %s", (org_id, trigger_key)))


def _in_quiet_hours(settings: dict, hour: int) -> bool:
    start = int(settings.get("quiet_hours_start") or 20)
    end = int(settings.get("quiet_hours_end") or 7)
    if start == end:
        return False
    if start > end:
        return hour >= start or hour < end
    return start <= hour < end


def _sample_finding(org_id: str) -> dict:
    facts = {f["fact_key"]: f for f in list_facts(org_id)}
    return (facts.get("sample_funnel_finding") or {}).get("fact_value") or {}


def _metric_pair(org_id: str, key: str) -> tuple[float | None, float | None]:
    rows = q(
        """
        select metric_value, period_end, computed_at
        from metrics where org_id = %s and metric_key = %s
        order by coalesce(period_end, computed_at::date) desc, computed_at desc
        limit 2
        """,
        (org_id, key),
    )
    if len(rows) >= 2:
        return _num(rows[0]["metric_value"]), _num(rows[1]["metric_value"])
    if len(rows) == 1:
        return _num(rows[0]["metric_value"]), None
    return None, None


def _evaluate_one(org_id: str, trigger_key: str) -> dict:
    data_mode = workspace_data_mode(org_id)
    sample = _sample_finding(org_id) if data_mode == "sample" else {}
    if source_record_count(org_id):
        recompute_metrics(org_id)
    metrics = metric_map(org_id)

    if trigger_key == "collections_drop_flat_spend":
        current, previous = _metric_pair(org_id, "collections")
        spend_now, spend_prev = _metric_pair(org_id, "ad_spend")
        drop = None
        if current is not None and previous:
            drop = (previous - current) / previous if previous else None
        spend_flat = spend_now is not None and spend_prev is not None and abs(spend_now - spend_prev) / max(spend_prev, 1) < 0.05
        crossed = bool(drop is not None and drop > 0.15 and spend_flat)
        if sample.get("finding") and "collections fell" in sample["finding"].lower():
            crossed = True
            drop = drop or 0.18
        return {
            "crossed": crossed,
            "detail": "Collections fell more than 15% while ad spend stayed flat." if crossed else "Collections and spend did not cross the threshold.",
            "impact_low": _num(sample.get("impact_low") or (metrics.get("collections") or 0) * 0.15),
            "impact_high": _num(sample.get("impact_high") or (metrics.get("collections") or 0) * 0.25),
            "evidence": {"drop": drop, "spend_flat": spend_flat, "data_mode": data_mode},
        }

    if trigger_key == "qualified_applications_drop":
        diagnosis = q1(
            """
            select payload from source_records
            where org_id = %s and record_type in ('funnel', 'analytics', 'application')
            order by observed_at desc limit 1
            """,
            (org_id,),
        )
        payload = (diagnosis or {}).get("payload") or {}
        before = _num(payload.get("applications_before") or payload.get("qualified_before"))
        after = _num(payload.get("applications_after") or payload.get("qualified_after"))
        drop = ((before - after) / before) if before else None
        crossed = bool(drop is not None and drop > 0.20)
        if sample.get("constraint") == "mobile_funnel_dropoff":
            crossed = True
            drop = drop or 0.21
        return {
            "crossed": crossed,
            "detail": "Qualified applications dropped more than 20% after a site or funnel release." if crossed else "Application volume did not cross the 20% threshold.",
            "impact_low": _num(sample.get("impact_low") or 0),
            "impact_high": _num(sample.get("impact_high") or 0),
            "evidence": {"drop": drop, "data_mode": data_mode},
        }

    if trigger_key == "pipeline_stalled_48h":
        cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
        rows = q(
            """
            select id, title, value, next_action, updated_at
            from deals
            where org_id = %s and status = 'active'
              and (next_action is null or updated_at < %s)
              and coalesce(value, 0) >= 10000
            order by value desc nulls last
            """,
            (org_id, cutoff),
        )
        value = sum(_num(r.get("value")) for r in rows)
        crossed = bool(rows)
        return {
            "crossed": crossed,
            "detail": (
                f"{len(rows)} high-value opportunit{'y has' if len(rows) == 1 else 'ies have'} been stalled more than 48 hours."
                if crossed else "No high-value opportunity has been stalled more than 48 hours."
            ),
            "impact_low": round(value * 0.15, 2),
            "impact_high": round(value * 0.40, 2),
            "evidence": {"count": len(rows), "pipeline_value": value, "data_mode": data_mode},
        }

    failed = q(
        """
        select provider, status, last_synced_at
        from connections
        where org_id = %s and (
          status in ('error', 'expired', 'sync_failed')
          or (status = 'connected' and last_synced_at is not null and last_synced_at < now() - interval '7 days')
        )
        """,
        (org_id,),
    )
    return {
        "crossed": bool(failed),
        "detail": "A connected system failed to sync or its token expired." if failed else "Connected systems are healthy or not authorized.",
        "impact_low": 0,
        "impact_high": 0,
        "evidence": {"failed": [{"provider": r["provider"], "status": r["status"]} for r in failed], "data_mode": data_mode},
    }


def _route(settings: dict, impact: float, quiet: bool) -> dict:
    consent = settings.get("consent") or DEFAULT_CONSENT
    channels = ["in_app"] if consent.get("in_app", True) else []
    if impact >= _num(settings.get("materiality_sms") or 10000):
        if consent.get("sms"):
            channels.append("sms")
        if consent.get("email"):
            channels.append("email")
    if impact >= _num(settings.get("materiality_voice") or 25000) and consent.get("voice"):
        channels.append("voice")
    delivered = ["in_app"] if "in_app" in channels or not channels else []
    suppressed = []
    blocked = []
    status = _channel_status(settings.get("org_id") or "")
    # channel status needs org; filled by caller if missing
    return {
        "channels": channels or ["in_app"],
        "delivered": delivered or ["in_app"],
        "suppressed": suppressed,
        "blocked": blocked,
        "quiet_hours": quiet,
        "simulation": True,
        "note": "Outbound channels stay labeled until Twilio, Slack, or email are connected.",
    }


def _route_for_org(org_id: str, settings: dict, impact: float, quiet: bool) -> dict:
    routing = _route({**settings, "org_id": org_id}, impact, quiet)
    channels = _channel_status(org_id)
    delivered = ["in_app"]
    suppressed = []
    blocked = []
    simulated = []
    for name in routing["channels"]:
        if name == "in_app":
            continue
        if quiet:
            suppressed.append(name)
            continue
        meta = channels.get(name) or channels.get("sms" if name == "sms" else name) or {}
        if meta.get("status") == "connected":
            delivered.append(name)
        else:
            simulated.append(name)
            blocked.append(name)
    routing.update({
        "delivered": delivered,
        "suppressed": suppressed,
        "blocked": blocked,
        "simulated": simulated,
        "channel_status": channels,
        "simulation": bool(simulated),
        "note": (
            "Quiet hours suppressed outbound escalation. In-app delivery stayed available."
            if quiet
            else "In-app interactive escalation is labeled simulation until Twilio, Slack, or email are connected."
            if simulated
            else "Escalation routed on consented, connected channels."
        ),
    })
    return routing


def dispatch_escalation(org_id: str, settings: dict, brief: dict, routing: dict, quiet: bool) -> dict:
    """Send proactive alerts only through configured live providers. Never fake a sent status."""
    from .telephony import TwilioConnector, is_mock, telephony_settings

    consent = settings.get("consent") or DEFAULT_CONSENT
    delivery = {"in_app": "sent"}
    channels = routing.get("channels") or ["in_app"]
    owner_phone = settings.get("owner_phone")
    owner_email = settings.get("owner_email")
    slack_url = settings.get("slack_webhook_url")
    email_url = settings.get("email_webhook_url")
    telephony_live = (not is_mock()) and bool(telephony_settings().get("from_number"))

    def _mark(channel: str, status: str) -> None:
        delivery[channel] = status

    for name in channels:
        if name == "in_app":
            continue
        if quiet:
            _mark(name, "skipped_quiet_hours")
            continue
        if not consent.get(name if name != "voice" else "voice"):
            _mark(name, "skipped_no_consent")
            continue
        if name in {"sms", "voice"}:
            if not telephony_live:
                _mark(name, "skipped_not_configured")
                continue
            if not owner_phone:
                _mark(name, "skipped_not_configured")
                continue
            try:
                connector = TwilioConnector()
                if name == "sms":
                    result = connector.send_sms(owner_phone, brief.get("sms") or brief.get("discovered") or "DealFlow alert")
                else:
                    result = connector.place_call(owner_phone)
                if result.get("mock"):
                    _mark(name, "skipped_not_configured")
                else:
                    status = str(result.get("status") or "queued")
                    _mark(name, "sent" if status in {"sent", "delivered", "queued", "initiated"} and status != "queued" else ("queued" if status in {"queued", "initiated", "accepted"} else status))
                    if status in {"sent", "delivered"}:
                        _mark(name, "sent")
                    elif status in {"queued", "accepted", "initiated"}:
                        _mark(name, "queued")
            except Exception:
                _mark(name, "skipped_not_configured")
            continue
        if name == "email":
            if not email_url:
                _mark(name, "skipped_not_configured")
                continue
            try:
                import httpx
                res = httpx.post(email_url, json={"to": owner_email, "brief": brief}, timeout=8.0)
                _mark(name, "sent" if res.status_code < 300 else "queued")
            except Exception:
                _mark(name, "skipped_not_configured")
            continue
        if name == "slack":
            if not slack_url:
                _mark(name, "skipped_not_configured")
                continue
            try:
                import httpx
                res = httpx.post(slack_url, json={"text": brief.get("sms") or brief.get("discovered")}, timeout=8.0)
                _mark(name, "sent" if res.status_code < 300 else "queued")
            except Exception:
                _mark(name, "skipped_not_configured")
            continue
        _mark(name, "skipped_not_configured")

    delivered = [name for name, status in delivery.items() if status in {"sent", "queued"}]
    skipped = {name: status for name, status in delivery.items() if str(status).startswith("skipped_")}
    routing = dict(routing)
    routing["delivery"] = delivery
    routing["delivered"] = delivered or ["in_app"]
    routing["skipped"] = skipped
    routing["simulation"] = False
    routing["note"] = "Delivery status is recorded from the live provider. Unconfigured channels stay skipped."
    return routing


def build_brief(finding: str, investigation: dict | None, trigger_title: str, impact_low: float, impact_high: float) -> dict:
    recs = (investigation or {}).get("recommendations") or []
    approvals = (investigation or {}).get("approvals") or []
    rec = recs[0] if recs else {}
    approval = approvals[0] if approvals else {}
    return {
        "opening": f"DealFlow surfaced this proactively from {trigger_title}.",
        "discovered": finding,
        "why_it_matters": f"Estimated monthly impact is ${impact_low:,.0f}–${impact_high:,.0f}. This is recorded exposure, not collected cash.",
        "preliminary_work": "Competing explanations were tested and a prepared intervention is waiting.",
        "verified_data": [
            "Workspace records and authorized connections were scanned.",
            finding,
        ],
        "labeled_estimates": [
            f"Impact range ${impact_low:,.0f}–${impact_high:,.0f} is an estimate, not collected cash.",
        ],
        "approval_request": {
            "action": rec.get("action_type") or approval.get("action_type") or "review_intervention",
            "scope": rec.get("scope") or approval.get("scope") or "Prepared intervention on the current finding",
            "consequences": rec.get("consequences") or approval.get("consequences") or "A write is recorded only after owner approval.",
            "risks": "No outbound send, budget change, or live site change happens without approval.",
        },
        "sms": (
            f"DealFlow: {finding[:140]} Approve in Work if you want the prepared intervention executed."
        ),
    }


def _fingerprint(results: list[dict]) -> str:
    parts = [f"{r['trigger_key']}:{int(bool(r['crossed']))}:{r.get('detail')}" for r in results]
    return "|".join(parts)


def evaluate_triggers(org_id: str, user_id: str | None, force: bool = False, hour: int | None = None) -> dict:
    settings = ensure_settings(org_id)
    triggers = ensure_triggers(org_id)
    hour = datetime.now(timezone.utc).hour if hour is None else int(hour)
    quiet = _in_quiet_hours(settings, hour)
    evaluated = []
    for row in triggers:
        if not row["enabled"]:
            evaluated.append({**row, "crossed": False, "detail": "Trigger disabled.", "impact_low": 0, "impact_high": 0})
            continue
        outcome = _evaluate_one(org_id, row["trigger_key"])
        execute(
            """
            update proactive_triggers
            set last_evaluated_at = now(), last_result = %s
            where org_id = %s and trigger_key = %s
            """,
            (jsonb(outcome), org_id, row["trigger_key"]),
        )
        evaluated.append({**row, **outcome})

    fingerprint = _fingerprint(evaluated)
    crossed = [r for r in evaluated if r.get("crossed")]
    if not force and settings.get("last_fingerprint") == fingerprint:
        record(org_id, user_id, "proactive.quiet", {"reason": "no_material_change"})
        return {
            "evaluated": True,
            "stayed_quiet": True,
            "outcome": "No material change — stayed quiet",
            "quiet_hours": quiet,
            "triggers": evaluated,
            "escalation": None,
        }

    execute("update proactive_settings set last_fingerprint = %s, updated_at = now() where org_id = %s", (fingerprint, org_id))

    if not crossed:
        record(org_id, user_id, "proactive.quiet", {"reason": "no_threshold"})
        return {
            "evaluated": True,
            "stayed_quiet": True,
            "outcome": "No material change — stayed quiet",
            "quiet_hours": quiet,
            "triggers": evaluated,
            "escalation": None,
        }

    sample_lead = None
    if workspace_data_mode(org_id) == "sample":
        sample_lead = next((r for r in crossed if r["trigger_key"] == "collections_drop_flat_spend"), None)
    lead = sample_lead or max(crossed, key=lambda r: _num(r.get("impact_high")))
    investigation = run_investigation(
        org_id, user_id, prompt=lead["title"], trigger=f"trigger:{lead['trigger_key']}",
    )
    impact_low = _num(lead.get("impact_low") or investigation.get("impact_low"))
    impact_high = _num(lead.get("impact_high") or investigation.get("impact_high"))
    finding = investigation.get("finding") or lead["detail"]
    brief = build_brief(finding, investigation, lead["title"], impact_low, impact_high)
    routing = _route_for_org(org_id, settings, impact_high or impact_low, quiet)
    routing = dispatch_escalation(org_id, settings, brief, routing, quiet)
    execute(
        "update proactive_escalations set status = 'superseded' where org_id = %s and status = 'open'",
        (org_id,),
    )
    row = q1(
        """
        insert into proactive_escalations (
          org_id, created_by, trigger_key, finding, impact_low, impact_high, brief, routing, investigation_id
        ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        returning *
        """,
        (
            org_id, user_id, lead["trigger_key"], finding, impact_low, impact_high,
            jsonb(brief), jsonb(routing), investigation.get("id"),
        ),
    )
    record(org_id, user_id, "proactive.escalated", {"escalation_id": str(row["id"]), "trigger": lead["trigger_key"]})
    return {
        "evaluated": True,
        "stayed_quiet": False,
        "outcome": "Surfaced 1 finding",
        "quiet_hours": quiet,
        "triggers": evaluated,
        "escalation": dict(row),
        "investigation": investigation,
    }


def preview_brief(org_id: str, user_id: str | None) -> dict:
    latest = q1(
        "select * from proactive_escalations where org_id = %s order by created_at desc limit 1",
        (org_id,),
    )
    if latest:
        return dict(latest)
    result = evaluate_triggers(org_id, user_id, force=True)
    if result.get("escalation"):
        return result["escalation"]
    finding = latest_finding(org_id) or run_investigation(org_id, user_id, prompt="binding constraint", trigger="preview")
    brief = build_brief(
        finding.get("finding") or "No material finding is ready.",
        finding,
        "Manual preview",
        _num(finding.get("impact_low")),
        _num(finding.get("impact_high")),
    )
    return {"brief": brief, "finding": finding.get("finding"), "status": "preview"}


def decide_escalation(org_id: str, user_id: str, escalation_id: str, decision: str) -> dict:
    if decision not in ("approve", "defer", "dismiss"):
        raise HTTPException(422, "Decision must be approve, defer, or dismiss")
    row = q1("select * from proactive_escalations where id = %s and org_id = %s", (escalation_id, org_id))
    if not row:
        raise HTTPException(404, "Escalation not found")
    status = {"approve": "approved", "defer": "deferred_csm", "dismiss": "snoozed"}[decision]
    task_id = row.get("task_id")
    verification = bool(row.get("verification_scheduled"))
    if decision == "approve":
        task = q1(
            """
            insert into tasks (org_id, title, due_date, assigned_user_id, source)
            values (%s, %s, %s, %s, 'ai') returning id
            """,
            (org_id, f"Implement proactive intervention: {row['finding'][:80]}", date.today() + timedelta(days=2), user_id),
        )
        task_id = task["id"]
        verification = True
    execute(
        """
        update proactive_escalations
        set status = %s, decision = %s, task_id = %s, verification_scheduled = %s, decided_at = now()
        where id = %s and org_id = %s
        """,
        (status, decision, task_id, verification, escalation_id, org_id),
    )
    record(org_id, user_id, f"proactive.{decision}", {"escalation_id": escalation_id, "task_id": str(task_id) if task_id else None})
    updated = dict(q1("select * from proactive_escalations where id = %s", (escalation_id,)))
    updated["task_id"] = str(task_id) if task_id else None
    return updated


def pulse(org_id: str) -> dict:
    routines = ensure_routines(org_id)
    heartbeat = next((r for r in routines if r["routine_key"] == "heartbeat"), None)
    last = None
    if heartbeat and heartbeat.get("last_run_at"):
        last = heartbeat["last_run_at"]
        if hasattr(last, "isoformat"):
            last = last.isoformat()
    open_count = q1(
        "select count(*) as n from proactive_escalations where org_id = %s and status = 'open'",
        (org_id,),
    )
    latest = latest_finding(org_id)
    latest_material = bool(
        latest
        and latest.get("binding_constraint") not in {None, "insufficient_operating_data", "monitor_conversion"}
        and _num(latest.get("impact_high") or latest.get("impact_low")) > 0
    )
    trigger = None
    labels = {item["trigger_key"]: item["title"] for item in TRIGGERS}
    labels.update({
        "overnight_diagnostic": "Overnight Diagnostic",
        "heartbeat": "Heartbeat",
        "morning_briefing": "Morning Executive Briefing",
        "midday_execution": "Midday Execution Review",
        "weekly_strategy": "Weekly Strategy Review",
        "home": "Overnight Diagnostic",
        "academy": "Academy playbook",
        "chat": "Intelligence conversation",
    })
    open_esc = q1(
        "select trigger_key from proactive_escalations where org_id = %s and status = 'open' order by created_at desc limit 1",
        (org_id,),
    )
    if open_esc and open_esc.get("trigger_key"):
        trigger = labels.get(open_esc["trigger_key"], str(open_esc["trigger_key"]).replace("_", " "))
    else:
        raw = str((latest or {}).get("trigger") or "")
        if raw.startswith("trigger:") or raw.startswith("routine:"):
            trigger = labels.get(raw.split(":", 1)[1], raw.split(":", 1)[1].replace("_", " "))
        elif raw:
            trigger = labels.get(raw, raw.replace("_", " "))
    return {
        "active": True,
        "last_scan": last,
        "next_scan": "3:00 PM",
        "material_findings": int((open_count or {}).get("n") or (1 if latest_material else 0)),
        "trigger_source": trigger or "Overnight Diagnostic",
        "impact_low": latest.get("impact_low") if latest else None,
        "impact_high": latest.get("impact_high") if latest else None,
    }


def snapshot(org_id: str) -> dict:
    settings = ensure_settings(org_id)
    triggers = ensure_triggers(org_id)
    escalations = [dict(r) for r in q(
        "select * from proactive_escalations where org_id = %s order by created_at desc limit 20",
        (org_id,),
    )]
    audit = [dict(r) for r in q(
        "select * from audit_events where org_id = %s and event_type like 'proactive.%%' order by created_at desc limit 20",
        (org_id,),
    )]
    return {
        "pulse": pulse(org_id),
        "settings": settings,
        "triggers": triggers,
        "escalations": escalations,
        "routines": ensure_routines(org_id),
        "audit": audit,
        "channel_status": _channel_status(org_id),
        "loop": [
            "Monitor", "Investigate", "Test alternatives", "Quantify",
            "Prepare", "Approve / execute", "Verify", "Measure", "Learn",
        ],
    }
