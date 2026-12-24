"""Proactive engine: triggers, quiet hours, anti-noise, materiality, Prompt-11 decisions."""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

psycopg = pytest.importorskip("psycopg")
DB_URL = os.environ.get("DATABASE_URL", "postgresql://dealflow:dealflow@localhost:5432/dealflow")


def _admin():
    try:
        return psycopg.connect(DB_URL, autocommit=True)
    except Exception:
        pytest.skip("database not reachable")


@pytest.fixture
def tenant():
    admin = _admin()
    org_id = admin.execute("insert into organizations (name) values ('Pulse Org') returning id").fetchone()[0]
    user_id = admin.execute(
        "insert into users (org_id, email, full_name) values (%s, %s, 'Pulse Owner') returning id",
        (org_id, f"pulse-{uuid.uuid4()}@test.local"),
    ).fetchone()[0]
    admin.execute("insert into profiles (org_id, user_id, completed_at) values (%s, %s, now())", (org_id, user_id))
    admin.execute(
        """
        insert into deals (org_id, title, owner_user_id, value, next_action, next_action_due, updated_at)
        values (%s, 'High-value stalled opportunity', %s, 88000, null, null, now() - interval '3 days')
        """,
        (org_id, user_id),
    )
    yield {"org": str(org_id), "user": str(user_id), "admin": admin}
    admin.execute("delete from organizations where id = %s", (org_id,))
    admin.close()


def test_event_triggers_evaluate_workspace_and_create_escalation(tenant):
    from app.services.proactivity import evaluate_triggers, snapshot

    result = evaluate_triggers(tenant["org"], tenant["user"], force=True, hour=11)
    assert result["evaluated"]
    keys = {row["trigger_key"] for row in result["triggers"]}
    assert {
        "collections_drop_flat_spend",
        "qualified_applications_drop",
        "pipeline_stalled_48h",
        "connection_sync_failure",
    } <= keys
    stalled = next(row for row in result["triggers"] if row["trigger_key"] == "pipeline_stalled_48h")
    assert stalled["crossed"] is True
    assert result["escalation"]
    assert result["escalation"]["brief"]["opening"]
    assert result["escalation"]["brief"]["approval_request"]["action"]
    snap = snapshot(tenant["org"])
    assert snap["pulse"]["active"] is True
    assert snap["escalations"]


def test_quiet_hours_suppress_outbound_but_keep_in_app(tenant):
    from app.services.proactivity import evaluate_triggers, update_settings

    update_settings(tenant["org"], {
        "quiet_hours_start": 20,
        "quiet_hours_end": 7,
        "consent": {"in_app": True, "email": True, "sms": True, "voice": True},
    })
    result = evaluate_triggers(tenant["org"], tenant["user"], force=True, hour=22)
    assert result["quiet_hours"] is True
    routing = result["escalation"]["routing"]
    assert "in_app" in routing["delivered"]
    assert routing["suppressed"]
    assert "voice" in routing["suppressed"] or "sms" in routing["suppressed"]


def test_anti_noise_stays_quiet_when_nothing_material_changed(tenant):
    from app.services.proactivity import evaluate_triggers

    first = evaluate_triggers(tenant["org"], tenant["user"], force=True, hour=11)
    assert first["escalation"]
    second = evaluate_triggers(tenant["org"], tenant["user"], force=False, hour=11)
    assert second["stayed_quiet"] is True
    assert second["outcome"] == "No material change — stayed quiet"


def test_materiality_threshold_routes_sms_and_voice(tenant):
    from app.services.proactivity import evaluate_triggers, update_settings

    update_settings(tenant["org"], {
        "materiality_sms": 10000,
        "materiality_voice": 25000,
        "consent": {"in_app": True, "email": True, "sms": True, "voice": True},
        "quiet_hours_start": 23,
        "quiet_hours_end": 23,
    })
    result = evaluate_triggers(tenant["org"], tenant["user"], force=True, hour=11)
    impact = float(result["escalation"]["impact_high"] or result["escalation"]["impact_low"] or 0)
    routing = result["escalation"]["routing"]
    if impact >= 25000:
        assert "voice" in routing["channels"]
    elif impact >= 10000:
        assert "sms" in routing["channels"]
    else:
        assert routing["channels"] == ["in_app"]


def test_prompt11_decision_records_audit_task_and_verification(tenant):
    from app.services.proactivity import decide_escalation, evaluate_triggers, snapshot

    created = evaluate_triggers(tenant["org"], tenant["user"], force=True, hour=11)
    escalation_id = str(created["escalation"]["id"])
    decided = decide_escalation(tenant["org"], tenant["user"], escalation_id, "approve")
    assert decided["status"] == "approved"
    assert decided["task_id"]
    assert decided["verification_scheduled"] is True
    snap = snapshot(tenant["org"])
    assert any(ev["event_type"].startswith("proactive.") for ev in snap["audit"])

    created2 = evaluate_triggers(tenant["org"], tenant["user"], force=True, hour=11)
    deferred = decide_escalation(tenant["org"], tenant["user"], str(created2["escalation"]["id"]), "defer")
    assert deferred["status"] == "deferred_csm"

    created3 = evaluate_triggers(tenant["org"], tenant["user"], force=True, hour=11)
    dismissed = decide_escalation(tenant["org"], tenant["user"], str(created3["escalation"]["id"]), "dismiss")
    assert dismissed["status"] == "snoozed"
