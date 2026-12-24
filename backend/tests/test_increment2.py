"""Increment 2: credentials, connectors, CSV, diagnosis, SSRF, lifecycle, routines, academy, network, membership."""
import os
import sys
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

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
    org_id = admin.execute("insert into organizations (name) values ('Inc2 Org') returning id").fetchone()[0]
    user_id = admin.execute(
        "insert into users (org_id, email, full_name) values (%s, %s, 'Inc Owner') returning id",
        (org_id, f"inc2-{uuid.uuid4()}@test.local"),
    ).fetchone()[0]
    admin.execute("insert into profiles (org_id, user_id, completed_at) values (%s, %s, now())", (org_id, user_id))
    admin.execute(
        """
        insert into deals (org_id, title, owner_user_id, value, next_action, next_action_due, updated_at)
        values (%s, 'Open operating opportunity', %s, 90000, null, null, now() - interval '9 days')
        """,
        (org_id, user_id),
    )
    yield {"org": str(org_id), "user": str(user_id), "admin": admin}
    admin.execute("delete from organizations where id = %s", (org_id,))
    admin.close()


@pytest.fixture(scope="module")
def client():
    try:
        psycopg.connect(DB_URL).close()
    except Exception:
        pytest.skip("database not reachable")
    from app.main import app
    return TestClient(app)


def _signup(client):
    email = f"inc2-{uuid.uuid4()}@example.com"
    res = client.post("/api/auth/signup", json={
        "email": email, "password": "password-12", "full_name": "Inc Owner", "org_name": "Inc Org",
    })
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_encrypted_credential_round_trip_and_never_plaintext(tenant):
    from app.services.crypto import decrypt_secret, encrypt_secret
    from app.services.connector_engine import load_credentials, _store_credentials, list_engine_connections

    token = encrypt_secret('{"api_key":"sk_live_example_secret"}')
    assert "sk_live_example_secret" not in token
    assert decrypt_secret(token) == '{"api_key":"sk_live_example_secret"}'

    list_engine_connections(tenant["org"])
    _store_credentials(tenant["org"], tenant["user"], "stripe", "api_key", {"api_key": "sk_live_example_secret"})
    stored = tenant["admin"].execute(
        "select ciphertext from connection_credentials where org_id = %s and provider = 'stripe'",
        (tenant["org"],),
    ).fetchone()[0]
    assert "sk_live_example_secret" not in stored
    loaded = load_credentials(tenant["org"], "stripe")
    assert loaded["api_key"] == "sk_live_example_secret"


def test_cross_tenant_credential_isolation(tenant):
    from app.services.connector_engine import _store_credentials, load_credentials, list_engine_connections

    other = _admin()
    org_b = other.execute("insert into organizations (name) values ('Other Inc2') returning id").fetchone()[0]
    user_b = other.execute(
        "insert into users (org_id, email, full_name) values (%s, %s, 'Other') returning id",
        (org_b, f"other-{uuid.uuid4()}@test.local"),
    ).fetchone()[0]
    list_engine_connections(tenant["org"])
    list_engine_connections(str(org_b))
    _store_credentials(tenant["org"], tenant["user"], "close", "api_key", {"api_key": "close_secret_aaa"})
    assert load_credentials(str(org_b), "close") is None
    other.execute("delete from organizations where id = %s", (org_b,))
    other.close()
    void = user_b
    assert void


def test_oauth_start_without_env_is_honest(tenant):
    from app.services.connector_engine import adapter_start, oauth_start

    start = oauth_start(tenant["org"], tenant["user"], "quickbooks")
    assert start["ok"] is False
    assert start["simulated"] is False
    assert "QUICKBOOKS_CLIENT_ID" in start["missing_env"]
    assert start["callback_url"].endswith("/api/connections/quickbooks/oauth/callback")

    pipedream = adapter_start(tenant["org"], tenant["user"], "hubspot", "pipedream")
    assert pipedream["ok"] is False
    assert pipedream["simulated"] is False
    composio = adapter_start(tenant["org"], tenant["user"], "hubspot", "composio")
    assert composio["ok"] is False


def test_oauth_revoke_clears_credentials(tenant):
    from app.services.connector_engine import _store_credentials, disconnect, load_credentials, list_engine_connections

    list_engine_connections(tenant["org"])
    _store_credentials(tenant["org"], tenant["user"], "gmail", "oauth", {"access_token": "tok_12345678"})
    assert load_credentials(tenant["org"], "gmail")
    disconnect(tenant["org"], tenant["user"], "gmail")
    assert load_credentials(tenant["org"], "gmail") is None


def test_api_key_validation_error_handling(tenant):
    from app.services.connector_engine import connect_api_key

    fake = MagicMock()
    fake.status_code = 401
    fake.json.return_value = {"error": "invalid"}
    with patch("app.services.connector_engine.httpx.Client") as client_cls:
        client_cls.return_value.__enter__.return_value.get.return_value = fake
        with pytest.raises(HTTPException) as exc:
            connect_api_key(tenant["org"], tenant["user"], "stripe", "sk_test_invalid_key")
        assert exc.value.status_code == 401


def test_api_key_success_persists_encrypted(tenant):
    from app.services.connector_engine import connect_api_key, load_credentials

    fake = MagicMock()
    fake.status_code = 200
    fake.json.return_value = {"id": "acct_123", "business_name": "Meridian"}
    with patch("app.services.connector_engine.httpx.Client") as client_cls:
        client_cls.return_value.__enter__.return_value.get.return_value = fake
        result = connect_api_key(tenant["org"], tenant["user"], "stripe", "sk_live_valid_key_99")
    assert result["status"] == "connected"
    assert "sk_live_valid_key_99" not in str(result)
    assert load_credentials(tenant["org"], "stripe")["api_key"] == "sk_live_valid_key_99"


def test_csv_ingestion_idempotency_and_investigation_math(tenant):
    from app.services.csv_import import import_csv
    from app.services.investigation import run_investigation
    from app.services.metrics import metric_map

    csv = "id,amount,status\nch_1,1200,succeeded\nch_2,800,succeeded\n"
    first = import_csv(tenant["org"], tenant["user"], "stripe.csv", csv, "stripe")
    second = import_csv(tenant["org"], tenant["user"], "stripe.csv", csv, "stripe")
    assert first["inserted"] == 2
    assert second["inserted"] == 0
    assert second["duplicates"] == 2
    assert metric_map(tenant["org"])["collections"] == 2000

    funnel = (
        "period,applications,mobile_form_errors,release_deployed,ad_spend_stable,collections_flat\n"
        "before,420,false,false,true,false\n"
        "after,330,true,true,true,false\n"
    )
    import_csv(tenant["org"], tenant["user"], "funnel.csv", funnel, "funnel")
    inv = run_investigation(tenant["org"], tenant["user"], prompt="why did applications fall")
    assert inv["binding_constraint"] == "mobile_form_release"
    assert any(h["status"] == "supported" for h in inv["hypotheses"])


@pytest.mark.parametrize("case,evidence", [
    ("mobile_form_release", {
        "applications_before": 420, "applications_after": 330,
        "mobile_form_errors": True, "release_deployed": True,
        "sales_conversion_drop": False, "traffic_mix_shift": False, "ad_ctr_drop": False,
        "lead_quality_drop": False, "pricing_objections_up": False, "collections_flat": False,
        "crm_applications_flat": False, "ga4_drop": True,
    }),
    ("tracking_only", {
        "applications_before": 420, "applications_after": 330,
        "ga4_drop": True, "crm_applications_flat": True, "collections_flat": True,
        "mobile_form_errors": False, "sales_conversion_drop": False, "traffic_mix_shift": False,
        "ad_ctr_drop": False, "lead_quality_drop": False, "pricing_objections_up": False,
    }),
    ("traffic_mix_shift", {
        "applications_before": 420, "applications_after": 330,
        "traffic_mix_shift": True, "mobile_form_errors": False, "sales_conversion_drop": False,
        "ad_ctr_drop": False, "lead_quality_drop": False, "pricing_objections_up": False,
        "collections_flat": False, "crm_applications_flat": False, "ga4_drop": True,
    }),
    ("sales_conversion", {
        "applications_before": 420, "applications_after": 330,
        "sales_conversion_drop": True, "collections_flat": False, "mobile_form_errors": False,
        "traffic_mix_shift": False, "ad_ctr_drop": False, "lead_quality_drop": False,
        "pricing_objections_up": False,
    }),
    ("ad_creative_fatigue", {
        "applications_before": 420, "applications_after": 330,
        "ad_ctr_drop": True, "ad_spend_stable": True, "mobile_form_errors": False,
        "sales_conversion_drop": False, "traffic_mix_shift": False, "lead_quality_drop": False,
        "pricing_objections_up": False,
    }),
    ("lead_quality", {
        "applications_before": 420, "applications_after": 330,
        "lead_quality_drop": True, "mobile_form_errors": False, "sales_conversion_drop": False,
        "traffic_mix_shift": False, "ad_ctr_drop": False, "pricing_objections_up": False,
    }),
    ("pricing_offer_friction", {
        "applications_before": 420, "applications_after": 330,
        "pricing_objections_up": True, "mobile_form_errors": False, "sales_conversion_drop": False,
        "traffic_mix_shift": False, "ad_ctr_drop": False, "lead_quality_drop": False,
    }),
    ("insufficient_evidence", {
        "applications_before": 420, "applications_after": 330,
    }),
])
def test_eight_case_competing_explanations(case, evidence):
    from app.services.funnel_diagnosis import diagnose_application_drop

    result = diagnose_application_drop(evidence)
    assert result["binding_constraint"] == case
    supported = [h for h in result["hypotheses"] if h["status"] == "supported"]
    assert len(supported) == 1
    assert supported[0]["case"] == case
    if case == "insufficient_evidence":
        assert result["confidence"] < 0.5


def test_ssrf_safe_website_analyzer():
    from app.services.website import analyze_url

    blocked = analyze_url("http://127.0.0.1/admin")
    assert blocked["ok"] is False
    private = analyze_url("http://192.168.1.10/")
    assert private["ok"] is False
    local = analyze_url("http://localhost:8000/")
    assert local["ok"] is False


def test_approval_execution_verification_audit(tenant):
    from app.auth import CurrentUser
    from app.services.execution import decide_approval, list_work, verify_execution
    from app.services.investigation import run_investigation

    inv = run_investigation(tenant["org"], tenant["user"], prompt="constraint")
    user = CurrentUser(id=tenant["user"], org_id=tenant["org"], email="x@test.local", full_name="Pat", role_key="established_operator")
    approval_id = str(inv["approvals"][0]["id"])
    executed = decide_approval(user, approval_id, "approved")
    assert executed["status"] == "completed"
    assert executed["verified"] is False
    verified = verify_execution(tenant["org"], str(executed["id"]), measured_impact=15000, actor_id=tenant["user"])
    assert verified["verified"] is True
    work = list_work(tenant["org"])
    assert work["executions"]
    assert work["outcomes"]
    assert any(ev["event_type"].startswith("approval.") or ev["event_type"].startswith("execution.") for ev in work["audit"])


def test_autonomous_routines_persist_and_run(tenant):
    from app.services.routines import ensure_routines, run_routine, update_routine

    rows = ensure_routines(tenant["org"])
    keys = {r["routine_key"] for r in rows}
    assert {"overnight_diagnostic", "heartbeat", "morning_briefing", "midday_execution", "weekly_strategy"} <= keys
    heartbeat = next(r for r in rows if r["routine_key"] == "heartbeat")
    assert "09:00" in heartbeat["schedule"] and "15:00" in heartbeat["schedule"]
    updated = update_routine(tenant["org"], "heartbeat", {"enabled": False, "quiet_hours_start": 22})
    assert updated["enabled"] is False
    ran = run_routine(tenant["org"], tenant["user"], "overnight_diagnostic", force=True)
    assert ran["investigation_id"]
    assert "sms" in ran["channel_status"]
    assert ran["channel_status"]["sms"]["status"] == "not_connected"


def test_academy_playbook_launch(tenant):
    from app.services.academy import list_playbooks, run_playbook

    ids = {p["id"] for p in list_playbooks()}
    assert "vertical_roofing" in ids
    assert "website_diagnosis" in ids
    result = run_playbook(tenant["org"], tenant["user"], "find_constraint")
    assert result["status"] == "completed"
    assert result["thread"]["id"]
    assert result["investigation"]["id"]


def test_network_intro_and_rsvp(tenant):
    from app.services.membership import network_snapshot, request_introduction, toggle_rsvp

    snap = network_snapshot(tenant["org"])
    assert snap["circles"]
    intro = request_introduction(tenant["org"], tenant["user"], snap["circles"][0]["name"], snap["circles"][0]["slug"])
    assert intro["status"] == "pending"
    event_id = str(snap["events"][0]["id"])
    going = toggle_rsvp(tenant["org"], tenant["user"], event_id)
    assert going["status"] == "going"
    cancelled = toggle_rsvp(tenant["org"], tenant["user"], event_id)
    assert cancelled["status"] == "cancelled"


def test_membership_onboarding_persistence(tenant):
    from app.services.membership import ensure_membership, toggle_onboarding_step

    snap = ensure_membership(tenant["org"])
    assert snap["csm"]["csm_name"] == "Sam Okonkwo"
    updated = toggle_onboarding_step(tenant["org"], 4, True)
    assert updated["onboarding"]["steps"][4]["status"] == "complete"
    again = ensure_membership(tenant["org"])
    assert again["onboarding"]["steps"][4]["status"] == "complete"


def test_analytical_sdk_is_read_only_and_audited(tenant):
    from app.services.analytical_sdk import call_tool
    from app.services.csv_import import import_csv

    import_csv(tenant["org"], tenant["user"], "pnl.csv", "revenue,cogs\n1000,400\n", "pnl")
    result = call_tool(tenant["org"], tenant["user"], "margin_leakage")
    assert result["revenue"] == 1000
    with pytest.raises(ValueError):
        call_tool(tenant["org"], tenant["user"], "delete_everything")
    n = tenant["admin"].execute("select count(*) from tool_call_audit where org_id = %s", (tenant["org"],)).fetchone()[0]
    assert n >= 1


def test_http_connections_catalog_and_oauth(client):
    headers = _signup(client)
    connections = client.get("/api/connections", headers=headers)
    assert connections.status_code == 200
    providers = {c["provider"] for c in connections.json()["connections"]}
    expected = {
        "stripe", "quickbooks", "xero", "whop", "hubspot", "gohighlevel", "close", "salesforce",
        "meta_ads", "google_ads", "ga4", "posthog", "gmail", "outlook", "slack", "twilio",
        "google_drive", "notion", "google_calendar", "calendly",
    }
    assert expected <= providers
    assert "pipedrive" not in providers
    assert "dealflow_pipeline" not in providers
    start = client.post("/api/connections/hubspot/oauth/start", headers=headers)
    assert start.status_code == 200
    assert start.json()["simulated"] is False
    assert start.json()["ok"] is False
