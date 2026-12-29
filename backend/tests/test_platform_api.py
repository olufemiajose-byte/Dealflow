"""HTTP coverage for platform and public funnel routes."""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

psycopg = pytest.importorskip("psycopg")
DB_URL = os.environ.get("DATABASE_URL", "postgresql://dealflow:dealflow@localhost:5432/dealflow")


@pytest.fixture(scope="module")
def client():
    try:
        psycopg.connect(DB_URL).close()
    except Exception:
        pytest.skip("database not reachable")
    from app.main import app
    return TestClient(app)


def _signup(client):
    email = f"api-{uuid.uuid4()}@example.com"
    res = client.post("/api/auth/signup", json={
        "email": email, "password": "password-12", "full_name": "Api Owner", "org_name": "Api Org",
    })
    assert res.status_code == 200, res.text
    token = res.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    body = client.get("/api/health").json()
    assert body["ok"] is True
    assert body["db"] == "ok"


def test_public_funnel_and_auth_platform(client):
    verts = client.get("/api/funnel/verticals")
    assert verts.status_code == 200
    assert verts.json()["verticals"]

    diag = client.post("/api/funnel/diagnostic", json={"industry": "roofing", "objectives": "Protect margin"})
    assert diag.status_code == 200
    assert "private" in diag.json()["disclaimer"].lower()

    apply_email = f"apply-{uuid.uuid4()}@example.com"
    apply = client.post("/api/funnel/apply", json={
        "full_name": "Jordan Lee",
        "email": apply_email,
        "company": "Lee Roofing",
        "industry": "roofing",
        "ownership_role": "Owner",
        "revenue_range": "5m_20m",
        "employees": "40",
        "objectives": "Lift job profit",
    })
    assert apply.status_code == 200
    assert apply.json()["qualification"] == "qualified"
    assert apply.json()["brief"]["title"]
    assert apply.json()["brief"]["first_30_days"]

    checkout = client.post("/api/membership/checkout", json={
        "application_id": apply.json()["id"],
        "email": apply_email,
    })
    assert checkout.status_code == 200
    body = checkout.json()
    assert body["configured"] is False
    assert body["url"] is None
    assert "Whop" in body["message"]
    assert "billing is configured" in body["message"]
    assert "application" in body["message"].lower()

    headers = _signup(client)
    home = client.get("/api/intelligence/home", headers=headers)
    assert home.status_code == 200
    assert home.json()["finding"]
    assert home.json()["pulse"]["active"] is True
    assert home.json()["proactivity"]["triggers"]

    connections = client.get("/api/connections", headers=headers)
    assert connections.status_code == 200
    providers = {c["provider"]: c for c in connections.json()["connections"]}
    assert providers["hubspot"]["status"] == "not_connected"

    academy = client.get("/api/academy/playbooks", headers=headers)
    assert academy.status_code == 200
    assert academy.json()["playbooks"]

    membership = client.get("/api/membership", headers=headers)
    assert membership.status_code == 200
    assert membership.json()["csm"]["csm_name"]

    network = client.get("/api/network", headers=headers)
    assert network.status_code == 200
    assert network.json()["circles"]
