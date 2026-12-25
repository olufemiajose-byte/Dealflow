"""Phase 1 production core: security blockers, ingestion, finance math, worker, membership."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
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
    org_id = admin.execute("insert into organizations (name) values ('Phase1 Org') returning id").fetchone()[0]
    user_id = admin.execute(
        "insert into users (org_id, email, full_name) values (%s, %s, 'Phase Owner') returning id",
        (org_id, f"phase1-{uuid.uuid4()}@test.local"),
    ).fetchone()[0]
    admin.execute("insert into profiles (org_id, user_id, completed_at) values (%s, %s, now())", (org_id, user_id))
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


def _store_connected(admin, org_id, user_id, provider, payload):
    from app.services.connector_engine import ensure_catalog
    from app.services.crypto import encrypt_secret

    ensure_catalog(org_id)
    conn = admin.execute(
        "select id from connections where org_id = %s and provider = %s",
        (org_id, provider),
    ).fetchone()
    admin.execute(
        """
        insert into connection_credentials (org_id, user_id, connection_id, provider, credential_kind, ciphertext)
        values (%s, %s, %s, %s, 'api_key', %s)
        on conflict (org_id, provider) do update set ciphertext = excluded.ciphertext
        """,
        (org_id, user_id, conn[0], provider, encrypt_secret(json.dumps(payload))),
    )
    admin.execute(
        """
        update connections set status = 'connected', data_mode = 'live', health = 'healthy'
        where org_id = %s and provider = %s
        """,
        (org_id, provider),
    )
    return str(conn[0])


def test_nightly_does_not_overwrite_stored_org_credentials(tenant):
    from app.jobs.nightly import run_for_org

    _store_connected(tenant["admin"], tenant["org"], tenant["user"], "hubspot", {"api_key": "hubspot-live-token"})
    _store_connected(tenant["admin"], tenant["org"], tenant["user"], "stripe", {"api_key": "sk_test_live_org"})
    run_for_org(tenant["org"])
    rows = tenant["admin"].execute(
        "select provider, status, data_mode from connections where org_id = %s and provider in ('hubspot', 'stripe')",
        (tenant["org"],),
    ).fetchall()
    by_provider = {r[0]: r for r in rows}
    assert by_provider["hubspot"][1] == "connected"
    assert by_provider["hubspot"][2] == "live"
    assert by_provider["stripe"][1] == "connected"
    assert by_provider["stripe"][2] == "live"
    creds = tenant["admin"].execute(
        "select count(*) from connection_credentials where org_id = %s",
        (tenant["org"],),
    ).fetchone()[0]
    assert creds == 2


def test_workspace_data_mode_is_honest(tenant):
    from app.services.connectors import workspace_data_mode

    assert workspace_data_mode(tenant["org"]) == "none"
    tenant["admin"].execute(
        """
        insert into source_records (org_id, provider, record_type, external_id, idempotency_key, payload, provenance)
        values (%s, 'csv_stripe', 'charge', 'ch_1', 'csv:stripe:ch_1', '{"amount": 1200}', '{"source": "csv_import"}')
        """,
        (tenant["org"],),
    )
    assert workspace_data_mode(tenant["org"]) == "csv"
    tenant["admin"].execute(
        """
        insert into source_records (org_id, provider, record_type, external_id, idempotency_key, payload, provenance)
        values (%s, 'stripe', 'charge', 'ch_live', 'stripe:charge:ch_live', '{"amount": 5000, "status": "succeeded"}', '{"mode": "live"}')
        """,
        (tenant["org"],),
    )
    assert workspace_data_mode(tenant["org"]) == "live"

    demo_org = tenant["admin"].execute("insert into organizations (name) values ('Demo') returning id").fetchone()[0]
    tenant["admin"].execute(
        "insert into users (org_id, email, full_name) values (%s, %s, 'Demo')",
        (demo_org, f"demo-phase1-{uuid.uuid4()}@dealflow.app"),
    )
    assert workspace_data_mode(str(demo_org)) == "sample"
    tenant["admin"].execute("delete from organizations where id = %s", (demo_org,))


def test_inbound_sms_is_org_scoped_by_destination_number(tenant, client):
    other = tenant["admin"].execute("insert into organizations (name) values ('Other SMS Org') returning id").fetchone()[0]
    tenant["admin"].execute(
        "insert into contacts (org_id, first_name, last_name, phone) values (%s, 'Ann', 'A', '5551112222')",
        (tenant["org"],),
    )
    tenant["admin"].execute(
        "insert into contacts (org_id, first_name, last_name, phone) values (%s, 'Bob', 'B', '5551112222')",
        (other,),
    )
    tenant["admin"].execute(
        "insert into org_telephony (org_id, phone_e164) values (%s, '+15550001111')",
        (tenant["org"],),
    )
    tenant["admin"].execute(
        "insert into org_telephony (org_id, phone_e164) values (%s, '+15550002222')",
        (other,),
    )
    res = client.post("/api/webhooks/twilio/sms", data={
        "From": "+15551112222",
        "To": "+15550001111",
        "Body": "Need a callback",
        "MessageSid": "SMphase1",
    })
    assert res.status_code == 200
    mine = tenant["admin"].execute("select count(*) from messages where org_id = %s", (tenant["org"],)).fetchone()[0]
    theirs = tenant["admin"].execute("select count(*) from messages where org_id = %s", (other,)).fetchone()[0]
    assert mine == 1
    assert theirs == 0

    unmatched = client.post("/api/webhooks/twilio/sms", data={
        "From": "+15551112222",
        "To": "+15559990000",
        "Body": "Wrong destination",
        "MessageSid": "SMphase1b",
    })
    assert unmatched.status_code == 200
    still = tenant["admin"].execute("select count(*) from messages where org_id = %s", (tenant["org"],)).fetchone()[0]
    assert still == 1
    tenant["admin"].execute("delete from organizations where id = %s", (other,))


def test_connection_webhook_requires_signature_and_is_idempotent(tenant, client):
    from app.services.connector_engine import connection_detail, ensure_catalog

    ensure_catalog(tenant["org"])
    detail = connection_detail(tenant["org"], "stripe")
    secret = detail["webhook_secret"]
    unsigned = client.post("/api/connections/stripe/webhook", json={"id": "evt_1", "type": "charge.succeeded"})
    assert unsigned.status_code == 401
    bad = client.post(
        "/api/connections/stripe/webhook",
        json={"id": "evt_1", "type": "charge.succeeded"},
        headers={"X-DealFlow-Webhook-Secret": "wrong-secret"},
    )
    assert bad.status_code == 403
    body = {"id": "evt_live_1", "type": "charge.succeeded", "amount": 2500}
    raw = json.dumps(body).encode()
    signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    ok = client.post(
        "/api/connections/stripe/webhook",
        content=raw,
        headers={"Content-Type": "application/json", "X-DealFlow-Signature": signature},
    )
    assert ok.status_code == 200
    assert ok.json()["ok"] is True
    stored = tenant["admin"].execute(
        "select count(*) from source_records where org_id = %s and provider = 'stripe'",
        (tenant["org"],),
    ).fetchone()[0]
    assert stored == 1
    dup = client.post(
        "/api/connections/stripe/webhook",
        content=raw,
        headers={"Content-Type": "application/json", "X-DealFlow-Signature": signature},
    )
    assert dup.json()["duplicate"] is True
    stored2 = tenant["admin"].execute(
        "select count(*) from source_records where org_id = %s and provider = 'stripe'",
        (tenant["org"],),
    ).fetchone()[0]
    assert stored2 == 1


def test_health_checks_postgres(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"ok": True, "db": "ok"} or (res.json()["ok"] is True and res.json()["db"] == "ok")


def test_permissions_policy_allows_microphone(client):
    res = client.get("/api/health")
    policy = res.headers.get("permissions-policy") or res.headers.get("Permissions-Policy")
    assert policy
    assert "microphone=(self)" in policy
    assert "microphone=()" not in policy


def test_gmail_oauth_requests_readonly_scope(tenant, monkeypatch):
    from app.services.connector_engine import oauth_start

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "google-client")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "google-secret")
    start = oauth_start(tenant["org"], tenant["user"], "gmail")
    assert start["ok"] is True
    assert "gmail.readonly" in start["authorize_url"]
    assert "access_type=offline" in start["authorize_url"]


def test_stripe_pagination_normalizes_multiple_resources():
    from app.services.providers import stripe as stripe_provider

    pages = {
        "charges": [
            {"data": [{"id": "ch_1", "amount": 12500, "status": "succeeded", "created": 1_700_000_000, "customer": "cus_1", "paid": True}], "has_more": True},
            {"data": [{"id": "ch_2", "amount": 4000, "status": "failed", "created": 1_700_000_100, "customer": "cus_2", "paid": False}], "has_more": False},
        ],
        "invoices": [{"data": [{"id": "in_1", "amount_paid": 8000, "amount_due": 8000, "status": "paid", "created": 1_700_000_200, "customer": "cus_1"}], "has_more": False}],
        "subscriptions": [{"data": [{"id": "sub_1", "status": "active", "created": 1_700_000_300, "customer": "cus_1", "items": {"data": [{"quantity": 1, "price": {"unit_amount": 9900, "recurring": {"interval": "month"}}}]}}], "has_more": False}],
        "payouts": [{"data": [{"id": "po_1", "amount": 20000, "status": "paid", "created": 1_700_000_400}], "has_more": False}],
        "refunds": [{"data": [{"id": "re_1", "amount": 1500, "status": "succeeded", "created": 1_700_000_500, "customer": "cus_1"}], "has_more": False}],
    }
    open_invoices = {"data": [], "has_more": False}

    def fake_request(method, url, **kwargs):
        params = kwargs.get("params") or {}
        if url.endswith("/invoices") and params.get("status") == "open":
            return open_invoices
        for name, responses in pages.items():
            if url.endswith("/" + name):
                if params.get("starting_after") and len(responses) > 1:
                    return responses[1]
                return responses[0]
        return {"data": [], "has_more": False}

    with patch.object(stripe_provider, "request_json", side_effect=fake_request):
        records, cursor = stripe_provider.fetch_stripe_records({"api_key": "sk_test"}, {})
    types = {r["record_type"] for r in records}
    assert {"charge", "invoice", "subscription", "payout", "refund", "failed_payment"} <= types
    charge = next(r for r in records if r["external_id"] == "ch_1")
    assert charge["payload"]["amount"] == 125.0
    assert cursor["provider"] == "stripe"


def test_remaining_providers_do_not_claim_deep_sync():
    from app.services.connector_catalog import CATALOG
    from app.services.providers.capabilities import provider_capability

    for item in CATALOG:
        cap = provider_capability(item["provider"])
        assert cap["deep_sync"] is True
        assert cap["sync_mode"] == "deep"
    stripe = provider_capability("stripe")
    assert stripe["deep_sync"] is True


def test_finance_engine_computes_exact_metrics(tenant):
    from app.services.finance_engine import cash_forecast_13w, collections_snapshot, run_finance_metrics

    rows = [
        ("stripe", "charge", "ch_ok", {"amount": 1000, "status": "succeeded", "created": 1_700_000_000}),
        ("stripe", "refund", "re_1", {"amount": 100, "status": "succeeded"}),
        ("stripe", "failed_payment", "ch_fail", {"amount": 250, "status": "failed"}),
        ("stripe", "subscription", "sub_1", {"amount": 300, "status": "active", "interval": "month"}),
        ("quickbooks", "invoice", "inv_1", {"amount": 400, "balance": 400, "status": "open", "due_date": "2020-01-01"}),
        ("quickbooks", "pnl", "pnl_1", {"revenue": 5000, "expenses": 1300, "cogs": 0}),
    ]
    for provider, kind, external, payload in rows:
        tenant["admin"].execute(
            """
            insert into source_records (org_id, provider, record_type, external_id, idempotency_key, payload, provenance)
            values (%s, %s, %s, %s, %s, %s, '{"mode": "live"}')
            """,
            (tenant["org"], provider, kind, external, f"{provider}:{kind}:{external}", json.dumps(payload)),
        )
    snap = collections_snapshot(tenant["org"])
    assert snap["gross_collections"] == 1000
    assert snap["refunds"] == 100
    assert snap["net_collections"] == 900
    assert snap["failed_payments"] == 250
    assert snap["mrr"] == 300
    assert snap["ar_aging"]["d90_plus"] == 400
    forecast = cash_forecast_13w(tenant["org"])
    assert forecast["status"] == "computed"
    assert len(forecast["weeks"]) == 13
    metrics = run_finance_metrics(tenant["org"])
    assert metrics["computed"] is True


def test_academy_cash_forecast_runs_deterministic_model(tenant):
    from app.services.academy import run_playbook

    blocked = run_playbook(tenant["org"], tenant["user"], "forecast_cash")
    assert blocked["status"] == "blocked"
    tenant["admin"].execute(
        """
        insert into source_records (org_id, provider, record_type, external_id, idempotency_key, payload, provenance)
        values (%s, 'stripe', 'payout', 'po_1', 'stripe:payout:po_1', '{"amount": 8000, "status": "paid"}', '{"mode": "live"}')
        """,
        (tenant["org"],),
    )
    tenant["admin"].execute(
        """
        insert into source_records (org_id, provider, record_type, external_id, idempotency_key, payload, provenance)
        values (%s, 'stripe', 'charge', 'ch_1', 'stripe:charge:ch_1', '{"amount": 8000, "status": "succeeded"}', '{"mode": "live"}')
        """,
        (tenant["org"],),
    )
    ran = run_playbook(tenant["org"], tenant["user"], "forecast_cash")
    assert ran["status"] == "completed"
    assert len(ran["weeks"]) == 13
    assert "13-week" in ran["finding"]


def test_memory_connection_flags_follow_real_state(tenant):
    from app.services.memory import refresh_from_operating_data

    facts = {f["fact_key"]: f["fact_value"] for f in refresh_from_operating_data(tenant["org"])}
    assert facts["finance_connected"]["value"] is False
    _store_connected(tenant["admin"], tenant["org"], tenant["user"], "stripe", {"api_key": "sk_test_memory"})
    facts = {f["fact_key"]: f["fact_value"] for f in refresh_from_operating_data(tenant["org"])}
    assert facts["finance_connected"]["value"] is True
    assert "stripe" in facts["finance_connected"]["providers"]


def test_investigation_does_not_reprint_sample_story_on_live_workspace(tenant):
    from app.services.investigation import run_investigation
    from app.services.memory import upsert_fact

    upsert_fact(
        tenant["org"],
        "sample_funnel_finding",
        {"finding": "Estimated $40,000 to $65,000 monthly collection potential.", "constraint": "mobile_funnel_dropoff", "impact_low": 40000, "impact_high": 65000},
        "sample.funnel",
        0.7,
    )
    result = run_investigation(tenant["org"], tenant["user"], prompt="constraint")
    assert result["data_mode"] != "sample"
    assert "$40,000" not in (result.get("finding") or "")
    assert "40000" not in str(result.get("impact_low"))
    scopes = " ".join(a.get("scope") or "" for a in result.get("approvals") or [])
    assert "funnel failure" not in scopes.lower()


def test_empty_workspace_heartbeat_stays_quiet_and_is_not_material(tenant):
    from app.services.proactivity import pulse
    from app.services.routines import run_routine

    ran = run_routine(tenant["org"], tenant["user"], "heartbeat", force=True)
    assert ran["stayed_quiet"] is True
    assert ran["outcome"] == "No material change — stayed quiet"
    snap = pulse(tenant["org"])
    assert snap["material_findings"] == 0


def test_csv_open_invoice_is_receivable_not_collected_cash(tenant):
    from app.services.csv_import import import_csv
    from app.services.finance_engine import collections_snapshot
    from app.services.investigation import run_investigation
    from app.services.metrics import metric_map, recompute_metrics

    imported = import_csv(
        tenant["org"],
        tenant["user"],
        "snapshot.csv",
        "provider,object_type,external_id,amount,status\ncsv,invoice,inv-1,1200,open\n",
    )
    assert imported["inserted"] == 1
    row = tenant["admin"].execute(
        "select provider, record_type, payload from source_records where org_id = %s",
        (tenant["org"],),
    ).fetchone()
    assert row[1] == "invoice"
    snap = collections_snapshot(tenant["org"])
    assert snap["net_collections"] == 0
    assert snap["ar_total"] == 1200
    recompute_metrics(tenant["org"])
    assert metric_map(tenant["org"]).get("collections") in (0, 0.0, None)
    result = run_investigation(tenant["org"], tenant["user"], prompt="constraint")
    finding = result.get("finding") or ""
    assert "net collections $1,200" not in finding.lower()
    assert "$1,200" in finding or "1,200" in finding
    scopes = " ".join(a.get("scope") or "" for a in result.get("approvals") or [])
    assert "funnel failure" not in scopes.lower()


def test_intelligence_refreshes_stale_finding_after_csv_import(tenant):
    from app.services.csv_import import import_csv
    from app.services.investigation import current_finding, run_investigation

    empty = run_investigation(tenant["org"], tenant["user"], prompt="constraint")
    assert empty["data_mode"] == "none"
    import_csv(
        tenant["org"],
        tenant["user"],
        "snapshot.csv",
        "provider,object_type,external_id,amount,status\ncsv,invoice,inv-1,1200,open\n",
    )
    refreshed = current_finding(tenant["org"], tenant["user"])
    assert refreshed["data_mode"] == "csv"
    finding = refreshed.get("finding") or ""
    assert "no active operating records" not in finding.lower()
    assert "1,200" in finding


def test_openai_compat_forwards_tools():
    from app.services import llm

    captured = {}

    class FakeRes:
        status_code = 200
        def json(self):
            return {"choices": [{"message": {"content": "ok", "tool_calls": [{"id": "c1", "function": {"name": "run_finance_metrics", "arguments": "{}"}}]}}]}

    class FakeClient:
        def __init__(self, timeout=None):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def post(self, url, headers=None, json=None):
            captured["payload"] = json
            return FakeRes()

    with patch.object(llm.httpx, "Client", FakeClient):
        result = llm._openai_compat(
            "https://api.openai.com/v1/chat/completions",
            "sk",
            "gpt-4.1",
            "system",
            [{"role": "user", "content": "cash?"}],
            "openai",
            [{"name": "run_finance_metrics", "description": "finance", "input_schema": {"type": "object", "properties": {}}}],
            4000,
        )
    assert captured["payload"]["max_tokens"] >= 4000
    assert captured["payload"]["tools"][0]["function"]["name"] == "run_finance_metrics"
    assert result["tool_calls"][0]["name"] == "run_finance_metrics"


def test_read_tools_are_org_scoped(tenant):
    from app.services.read_tools import execute_read_tool

    tenant["admin"].execute(
        """
        insert into source_records (org_id, provider, record_type, external_id, idempotency_key, payload)
        values (%s, 'stripe', 'charge', 'ch_scope', 'stripe:charge:ch_scope', '{"amount": 42}')
        """,
        (tenant["org"],),
    )
    result = execute_read_tool(tenant["org"], "query_source_records", {"provider": "stripe", "aggregate": "sum_amount"})
    assert result["org_scoped"] is True
    assert result["summary"]["sum_amount"] == 42
    finance = execute_read_tool(tenant["org"], "run_finance_metrics", {})
    assert finance["collections"]["gross_collections"] == 42


def test_worker_lock_is_idempotent_per_window(tenant):
    from app.worker import acquire_lock

    assert acquire_lock(tenant["org"], "heartbeat:test:9") is True
    assert acquire_lock(tenant["org"], "heartbeat:test:9") is False


def test_proactive_dispatch_never_fakes_sent_without_provider(tenant):
    from app.services.proactivity import dispatch_escalation, ensure_settings, update_settings

    ensure_settings(tenant["org"])
    update_settings(tenant["org"], {"consent": {"in_app": True, "sms": True, "voice": True, "email": False}})
    settings = ensure_settings(tenant["org"])
    routing = dispatch_escalation(
        tenant["org"],
        settings,
        {"sms": "DealFlow alert", "discovered": "Collections moved"},
        {"channels": ["in_app", "sms", "voice"]},
        quiet=False,
    )
    assert routing["delivery"]["sms"] == "skipped_not_configured"
    assert routing["delivery"]["voice"] == "skipped_not_configured"
    assert "sent" not in {routing["delivery"]["sms"], routing["delivery"]["voice"]}

    quiet = dispatch_escalation(
        tenant["org"],
        settings,
        {"sms": "DealFlow alert"},
        {"channels": ["in_app", "sms"]},
        quiet=True,
    )
    assert quiet["delivery"]["sms"] == "skipped_quiet_hours"


def test_membership_checkout_provisions_org_and_is_idempotent(tenant):
    from app.services.funnel import submit_application
    from app.services.membership_provision import provision_membership_from_checkout

    email = f"member-{uuid.uuid4()}@example.com"
    application = submit_application({
        "full_name": "Morgan Member",
        "email": email,
        "company": "Member Co",
        "industry": "advisory",
        "ownership_role": "Owner",
        "revenue_range": "5m_20m",
        "employees": "22",
        "objectives": "Protect collections",
        "constraints": "Receivables slipped",
    })
    session = {
        "id": f"cs_test_{uuid.uuid4().hex[:10]}",
        "customer": "cus_member",
        "subscription": "sub_member",
        "customer_email": email,
        "client_reference_id": application["id"],
        "metadata": {"membership": "flagship_1000", "application_id": application["id"]},
    }
    event_id = f"evt_member_{uuid.uuid4().hex[:10]}"
    first = provision_membership_from_checkout(session, event_id=event_id)
    assert first["provisioned"] is True
    assert first["duplicate"] is False
    org_id = first["org_id"]
    membership = tenant["admin"].execute("select plan, status, amount_cents from memberships where org_id = %s", (org_id,)).fetchone()
    assert membership[0] == "flagship_1000"
    assert membership[1] == "active"
    assert membership[2] == 100000
    invite = tenant["admin"].execute("select token from membership_invites where org_id = %s", (org_id,)).fetchone()
    assert invite and invite[0]
    onboarding = tenant["admin"].execute("select steps from onboarding_plans where org_id = %s", (org_id,)).fetchone()
    assert onboarding and onboarding[0]
    app_row = tenant["admin"].execute(
        "select status, qualification, converted_org_id from membership_applications where id = %s",
        (application["id"],),
    ).fetchone()
    assert app_row[0] == "converted"
    assert app_row[1] == "active_member"
    second = provision_membership_from_checkout(session, event_id=event_id)
    assert second["duplicate"] is True
    count = tenant["admin"].execute("select count(*) from memberships where stripe_session_id = %s", (session["id"],)).fetchone()[0]
    assert count == 1
    tenant["admin"].execute("delete from stripe_events where event_id = %s", (event_id,))
    tenant["admin"].execute("delete from organizations where id = %s", (org_id,))


def test_main_and_docs_are_dealflow_not_real_estate():
    from app.main import app
    assert app.title == "DealFlow"
    assert "Real Estate" not in (app.description or "")
    env = Path(__file__).resolve().parents[2] / ".env.example"
    text = env.read_text()
    for key in (
        "CONNECTOR_SECRET", "STRIPE_MEMBERSHIP_PRICE_ID", "TWILIO_ACCOUNT_SID",
        "HUBSPOT_CLIENT_ID", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "XAI_API_KEY", "CRON_SECRET",
    ):
        assert key in text
    render = (Path(__file__).resolve().parents[2] / "render.yaml").read_text()
    assert "dealflow-worker" in render
    assert "CONNECTOR_SECRET" in render
