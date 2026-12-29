"""Whop membership checkout URLs and webhook auto-provisioning."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from app.config import get_settings
from app.services.whop_webhooks import (
    extract_membership_event,
    verify_legacy_whop_signature,
    verify_standard_webhook,
    verify_whop_signature,
)

psycopg = pytest.importorskip("psycopg")
DB_URL = os.environ.get("DATABASE_URL", "postgresql://dealflow:dealflow@localhost:5432/dealflow")

WHOP_SECRET = "ws_test_dealflow_webhook_secret"
WHOP_PLAN = "plan_Lqw2ejcMvo7HG"
WHOP_CHECKOUT = "https://whop.com/checkout/plan_Lqw2ejcMvo7HG"


def _admin():
    try:
        return psycopg.connect(DB_URL, autocommit=True)
    except Exception:
        pytest.skip("database not reachable")


def _clear_settings():
    get_settings.cache_clear()


@pytest.fixture
def whop_env(monkeypatch):
    monkeypatch.setenv("WHOP_CHECKOUT_URL", WHOP_CHECKOUT)
    monkeypatch.setenv("WHOP_PLAN_ID", WHOP_PLAN)
    monkeypatch.setenv("WHOP_COMPANY_ID", "biz_jV4XLWpff4qb7I")
    monkeypatch.setenv("WHOP_WEBHOOK_SECRET", WHOP_SECRET)
    monkeypatch.delenv("WHOP_API_KEY", raising=False)
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
    monkeypatch.delenv("STRIPE_MEMBERSHIP_PRICE_ID", raising=False)
    _clear_settings()
    yield
    _clear_settings()


def _standard_headers(payload: bytes, secret: str = WHOP_SECRET, timestamp: int | None = None) -> dict:
    msg_id = f"msg_{uuid.uuid4().hex[:16]}"
    ts = str(timestamp if timestamp is not None else int(time.time()))
    signed = f"{msg_id}.{ts}.".encode("utf-8") + payload
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).digest()
    signature = base64.b64encode(digest).decode("ascii")
    return {
        "webhook-id": msg_id,
        "webhook-timestamp": ts,
        "webhook-signature": f"v1,{signature}",
    }


def test_direct_whop_checkout_url_includes_email_and_application(whop_env):
    from app.services.funnel import submit_application
    from app.services.membership_checkout import create_membership_checkout

    email = f"whop-{uuid.uuid4()}@example.com"
    application = submit_application({
        "full_name": "Whop Buyer",
        "email": email,
        "company": "Buyer Co",
        "industry": "advisory",
        "ownership_role": "Owner",
        "revenue_range": "5m_20m",
        "employees": "11",
        "objectives": "Protect collections",
        "constraints": "Receivables slipped",
    })
    result = create_membership_checkout(application["id"], email)
    assert result["provider"] == "whop"
    assert result["live"] is True
    assert result["configured"] is True
    assert result["checkout_url"].startswith(WHOP_CHECKOUT)
    assert "email=" in result["checkout_url"]
    assert "metadata%5Bapplication_id%5D=" in result["checkout_url"] or "metadata[application_id]=" in result["checkout_url"]
    assert result["url"] == result["checkout_url"]


def test_whop_api_checkout_falls_back_to_plan_url(whop_env, monkeypatch):
    from app.services.funnel import submit_application
    from app.services import membership_checkout

    monkeypatch.setenv("WHOP_API_KEY", "whop_test_key")
    _clear_settings()

    def boom(*args, **kwargs):
        raise RuntimeError("whop api down")

    monkeypatch.setattr(membership_checkout.httpx, "Client", boom)
    email = f"whop-fallback-{uuid.uuid4()}@example.com"
    application = submit_application({
        "full_name": "Fallback Buyer",
        "email": email,
        "company": "Fallback Co",
        "industry": "advisory",
        "ownership_role": "Owner",
        "revenue_range": "5m_20m",
        "employees": "9",
        "objectives": "Protect collections",
        "constraints": "Receivables slipped",
    })
    result = membership_checkout.create_membership_checkout(application["id"], email)
    assert result["provider"] == "whop"
    assert result["checkout_url"].startswith(WHOP_CHECKOUT)


def test_standard_webhook_signature_round_trip():
    payload = b'{"id":"msg_bQPHmO2eBnHYtWWuxAN9K3Xd","type":"payment.succeeded","api_version":"v1"}'
    secret = "ws_0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    headers = {
        "webhook-id": "msg_bQPHmO2eBnHYtWWuxAN9K3Xd",
        "webhook-timestamp": "1786381404",
        "webhook-signature": "v1,046B11XXOpx7zrQSTM+XYW8FwYZ+NqHCuvMDAF5Wr/A=",
    }
    assert verify_standard_webhook(secret, payload, headers, now=1786381404, tolerance=10**12)
    assert not verify_standard_webhook(secret, payload, {**headers, "webhook-signature": "v1,deadbeef"}, now=1786381404, tolerance=10**12)


def test_legacy_x_whop_signature_hex_and_base64():
    payload = b'{"action":"payment.succeeded"}'
    digest = hmac.new(WHOP_SECRET.encode("utf-8"), payload, hashlib.sha256).digest()
    assert verify_legacy_whop_signature(WHOP_SECRET, payload, digest.hex())
    assert verify_legacy_whop_signature(WHOP_SECRET, payload, base64.b64encode(digest).decode("ascii"))
    assert not verify_legacy_whop_signature(WHOP_SECRET, payload, "nope")
    headers = {"x-whop-signature": digest.hex()}
    assert verify_whop_signature(WHOP_SECRET, payload, headers)


def test_extract_membership_event_reads_nested_fields():
    event = {
        "id": "evt_1",
        "type": "payment.succeeded",
        "data": {
            "id": "pay_123",
            "customer_email": "Paid.Member@Example.com",
            "membership_id": "mem_999",
            "variant_id": WHOP_PLAN,
            "metadata": {"application_id": "app-1", "company": "Paid Co"},
            "user": {"id": "user_1", "name": "Paid Member"},
        },
    }
    extracted = extract_membership_event(event)
    assert extracted["email"] == "paid.member@example.com"
    assert extracted["application_id"] == "app-1"
    assert extracted["membership_id"] == "mem_999"
    assert extracted["plan_id"] == WHOP_PLAN
    assert extracted["name"] == "Paid Member"


def test_whop_webhook_rejects_missing_and_invalid_signatures(whop_env):
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    payload = {"id": "evt_missing", "type": "payment.succeeded", "data": {"customer_email": "a@example.com"}}
    missing = client.post("/api/webhooks/whop", json=payload)
    assert missing.status_code == 401

    raw = json.dumps(payload).encode("utf-8")
    bad = client.post(
        "/api/webhooks/whop",
        content=raw,
        headers={
            "content-type": "application/json",
            "webhook-id": "msg_bad",
            "webhook-timestamp": str(int(time.time())),
            "webhook-signature": "v1,not-a-valid-signature",
        },
    )
    assert bad.status_code == 401


def test_whop_webhook_returns_503_when_secret_unset(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.delenv("WHOP_WEBHOOK_SECRET", raising=False)
    _clear_settings()
    client = TestClient(app)
    res = client.post("/api/webhooks/whop", json={"type": "payment.succeeded"})
    assert res.status_code == 503
    _clear_settings()


def test_whop_webhook_provisions_workspace_idempotently(whop_env):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services.funnel import submit_application

    admin = _admin()
    email = f"whop-paid-{uuid.uuid4()}@example.com"
    application = submit_application({
        "full_name": "Paid Member",
        "email": email,
        "company": "Paid Member Co",
        "industry": "advisory",
        "ownership_role": "Owner",
        "revenue_range": "5m_20m",
        "employees": "14",
        "objectives": "Protect collections",
        "constraints": "Receivables slipped",
    })
    event_id = f"evt_whop_{uuid.uuid4().hex[:10]}"
    payload = {
        "id": event_id,
        "type": "payment.succeeded",
        "data": {
            "id": f"pay_{uuid.uuid4().hex[:10]}",
            "customer_email": email,
            "membership_id": f"mem_{uuid.uuid4().hex[:10]}",
            "variant_id": WHOP_PLAN,
            "user": {"name": "Paid Member", "email": email},
            "metadata": {
                "application_id": application["id"],
                "membership": "flagship_1000",
                "company": "Paid Member Co",
            },
        },
    }
    raw = json.dumps(payload).encode("utf-8")
    headers = {"content-type": "application/json", **_standard_headers(raw)}
    client = TestClient(app)
    first = client.post("/api/webhooks/whop", content=raw, headers=headers)
    assert first.status_code == 200, first.text
    user = admin.execute("select org_id from users where email = %s", (email,)).fetchone()
    assert user
    org_id = user[0]
    membership = admin.execute(
        "select plan, status, amount_cents from memberships where org_id = %s",
        (org_id,),
    ).fetchone()
    assert membership[0] == "flagship_1000"
    assert membership[1] == "active"
    assert membership[2] == 100000
    app_row = admin.execute(
        "select status, converted_org_id from membership_applications where id = %s",
        (application["id"],),
    ).fetchone()
    assert app_row[0] == "converted"
    second = client.post("/api/webhooks/whop", content=raw, headers=headers)
    assert second.status_code == 200
    count = admin.execute("select count(*) from memberships where org_id = %s", (org_id,)).fetchone()[0]
    assert count == 1
    invites = admin.execute("select count(*) from membership_invites where org_id = %s", (org_id,)).fetchone()[0]
    assert invites == 1

    valid_payload = {
        "id": f"evt_valid_{uuid.uuid4().hex[:10]}",
        "action": "membership_went_valid",
        "data": {
            "id": payload["data"]["membership_id"],
            "user_email": email,
            "plan_id": WHOP_PLAN,
            "metadata": {"application_id": application["id"]},
        },
    }
    valid_raw = json.dumps(valid_payload).encode("utf-8")
    valid_headers = {"content-type": "application/json", **_standard_headers(valid_raw)}
    third = client.post("/api/webhooks/whop", content=valid_raw, headers=valid_headers)
    assert third.status_code == 200
    count_after = admin.execute("select count(*) from memberships where org_id = %s", (org_id,)).fetchone()[0]
    assert count_after == 1
    admin.execute("delete from stripe_events where event_id in (%s, %s)", (event_id, valid_payload["id"]))
    admin.execute("delete from organizations where id = %s", (org_id,))
    admin.close()


def test_config_ai_mock_considers_openai_and_xai(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("AI_MOCK", "false")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-test")
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    _clear_settings()
    client = TestClient(app)
    body = client.get("/api/config").json()
    assert body["ai_mock"] is False
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("XAI_API_KEY", "xai-test")
    _clear_settings()
    body = client.get("/api/config").json()
    assert body["ai_mock"] is False
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    _clear_settings()
    body = client.get("/api/config").json()
    assert body["ai_mock"] is True
    _clear_settings()
