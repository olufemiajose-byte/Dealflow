"""Focused tests for the developer/homebuilder permit follow-through skill.

Covers provider-neutral synthetic inputs, strict no-fabrication boundaries,
source-attributed policy usage, authenticated tenant-safe API behavior,
and reuse of the confirmation-based services/actions.py write path.
"""
import json
import pathlib
import sys
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.auth import CurrentUser, get_current_user
from app.main import app
from app.services import permit_followthrough as pf


def _user(org_id: str = "org-alpha", user_id: str = "user-alpha") -> CurrentUser:
    return CurrentUser(
        id=user_id,
        org_id=org_id,
        email=f"{user_id}@builder.local",
        full_name="Builder Ops",
        role_key="developer",
    )


def test_synthetic_overdue_permit_with_blocker_policy_and_recipient():
    result = pf.evaluate_permit_followthrough(
        deal_id="deal-101",
        as_of_date=date(2026, 12, 8),
        permit={
            "permit_number": "BP-2026-04182",
            "permit_type": "grading permit",
            "project_name": "Oakridge 12-Lot Subdivision",
            "property_address": "410 Oakridge Ln, Austin, TX 78737",
            "parcel_apn": "04-1928-0311",
            "county": "Travis",
            "state": "TX",
            "recorded_status": "Revisions Requested",
            "deadline": "2026-12-05",
            "deadline_label": "plan check resubmittal deadline",
            "blocker": "County engineer requested updated stormwater detention calc sheet S-3",
            "official_portal_url": "https://abc.austintexas.gov/web/permit/public-search-other",
            "source_system": "procore",
            "source_record_id": "PROC-PERMIT-889",
        },
        county_contact={
            "name": "Dana Morales",
            "department": "Travis County Development Services",
            "email": "permits@traviscountytx.gov",
            "source_ref": "procore_directory:contact-42",
        },
        policy_sources=[
            {
                "title": "Travis County Grading Resubmittal Policy",
                "instructions": (
                    "1. Upload stamped PDF revision package with comment response letter via portal.\n"
                    "2. Email assigned reviewer with permit number in subject line to trigger re-intake.\n"
                    "3. Confirm resubmittal fee waiver if within 180 days of initial review."
                ),
                "source_ref": "Travis County Dev Services SOP v2026.2",
                "source_type": "official_instructions",
                "official_url": "https://www.traviscountytx.gov/tnr/development-services",
            }
        ],
    )

    assert result["skill"] == "developer_permit_followthrough"
    assert result["status"] == "action_required"

    assessment = result["permit_assessment"]
    assert assessment["deadline_flag"] == "overdue"
    assert assessment["days_until_deadline"] == -3
    assert assessment["blocker_flagged"] is True
    assert assessment["recorded_status"] == "Revisions Requested"
    assert assessment["permit_number"] == "BP-2026-04182"
    assert assessment["source_system"] == "procore"
    assert "https://abc.austintexas.gov/web/permit/public-search-other" in assessment["official_links"]
    assert "https://www.traviscountytx.gov/tnr/development-services" in assessment["official_links"]

    guidance = result["policy_guidance"]
    assert guidance["has_policy_basis"] is True
    assert guidance["applied_sources"][0]["source_ref"] == "Travis County Dev Services SOP v2026.2"
    assert len(guidance["steps_from_policy"]) >= 2

    draft = result["county_email_draft"]
    assert draft is not None
    assert draft["to"] == "permits@traviscountytx.gov"
    assert draft["recipient_source_ref"] == "procore_directory:contact-42"
    assert draft["send_status"] == "draft_only_no_email_connector"
    assert "BP-2026-04182" in draft["subject"]
    assert "stormwater detention calc sheet S-3" in draft["body"]
    assert "Travis County Dev Services SOP v2026.2" in draft["body"]

    caps = result["connector_capabilities"]
    assert caps["permit_portal_connector"]["configured"] is False
    assert caps["permit_portal_connector"]["can_fetch_live_status"] is False
    assert caps["email_connector"]["configured"] is False
    assert caps["email_connector"]["can_send_email"] is False

    action_types = [a["type"] for a in result["proposed_actions"]]
    assert action_types == ["save_draft", "create_task", "set_next_action"]
    assert result["proposed_actions"][0]["payload"]["doc_type"] == "county_permit_email_draft"
    assert result["proposed_actions"][1]["payload"]["due_in_days"] == 0

    serialized = json.dumps(result)
    assert "\u2014" not in serialized and "\u2013" not in serialized


def test_never_invents_status_or_draft_when_recipient_missing():
    result = pf.evaluate_permit_followthrough(
        as_of_date=date(2026, 12, 8),
        permit={
            "permit_type": "building permit",
            "project_name": "Cedar Creek Townhomes",
            "county": "Wake",
            "state": "NC",
            "deadline": "2026-12-11",
            "blocker": "Waiting on fire marshal hydrant flow sign-off",
        },
        county_contact=None,
        policy_sources=[],
    )

    assert result["status"] == "blocked_missing_evidence"
    assert result["permit_assessment"]["recorded_status"] == "unrecorded"
    assert result["permit_assessment"]["deadline_flag"] == "due_soon"
    assert result["permit_assessment"]["days_until_deadline"] == 3
    assert result["county_email_draft"] is None
    assert result["draft_eligibility"]["ready"] is False
    assert "recorded_county_recipient_email" in result["draft_eligibility"]["missing_fields"]
    assert any("No recorded permit status" in gap for gap in result["permit_assessment"]["data_gaps"])
    assert [a["type"] for a in result["proposed_actions"]] == ["create_task"]


def test_withholds_draft_when_only_email_without_permit_evidence():
    result = pf.evaluate_permit_followthrough(
        as_of_date=date(2026, 12, 8),
        permit={"project_name": "Empty Lot"},
        county_contact={"email": "permits@county.gov"},
    )
    assert result["status"] == "no_recorded_permit_data"
    assert result["county_email_draft"] is None
    assert "recorded_permit_evidence" in result["draft_eligibility"]["missing_fields"]
    assert result["proposed_actions"] == []


def test_endpoints_require_authentication():
    client = TestClient(app)
    r1 = client.post("/api/permits/follow-through", json={})
    r2 = client.get("/api/permits/flagged")
    r3 = client.post("/api/permits/confirm-action", json={"action": {"type": "create_task", "payload": {"title": "x"}}})
    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r3.status_code == 401


def test_api_tenant_isolation_and_db_hydration(monkeypatch):
    org_a_user = _user(org_id="org-a", user_id="user-a")
    org_b_user = _user(org_id="org-b", user_id="user-b")

    deals_db = {
        ("deal-a1", "org-a"): {
            "id": "deal-a1",
            "title": "Maple Ridge 8-Unit",
            "stage": "due_diligence",
            "next_action": "Submit grading permit revisions",
            "next_action_due": date(2026, 12, 10),
            "property_apn": "11-22-3344",
            "property_address": "88 Maple Ridge Rd, Raleigh, NC",
            "property_county": "Wake",
            "property_state": "NC",
            "contact_first_name": None,
            "contact_last_name": None,
            "contact_email": None,
            "contact_phone": None,
            "contact_type": None,
            "contact_id": None,
        }
    }

    def fake_q1(sql, params=()):
        if "from deals d" in sql:
            return deals_db.get((params[0], params[1]))
        return None

    def fake_q(sql, params=()):
        if "from tasks" in sql:
            org_id, deal_id = params[0], params[1]
            if org_id == "org-a" and deal_id == "deal-a1":
                return [{"id": "t-1", "title": "Grading permit resubmittal due", "due_date": date(2026, 12, 9)}]
            return []
        if "from notes" in sql:
            org_id, deal_id = params[0], params[1]
            if org_id == "org-a" and deal_id == "deal-a1":
                return [
                    {
                        "id": "n-1",
                        "body": (
                            "Permit #GP-2026-9910. Blocker: Missing erosion control bond receipt. "
                            "County reviewer email: grading@wakegov.com "
                            "Portal: https://permitportal.wake.gov/status"
                        ),
                    }
                ]
            return []
        if "from knowledge_items" in sql:
            org_id = params[1]
            if org_id == "org-a":
                return [
                    {
                        "id": "ki-7",
                        "kind": "sop",
                        "content": "Wake County Grading Permit SOP: Attach signed bond receipt before re-review.",
                        "source_ref": "Wake County Grading SOP 2026",
                        "created_at": "2026-11-01",
                        "rank": 0.9,
                    }
                ]
            return []
        return []

    monkeypatch.setattr(pf, "q1", fake_q1)
    monkeypatch.setattr(pf, "q", fake_q)

    client = TestClient(app)

    # Org A succeeds and hydrates deal, task deadline, note blocker/email/URL, and org knowledge SOP
    app.dependency_overrides[get_current_user] = lambda: org_a_user
    try:
        res_a = client.post(
            "/api/permits/follow-through",
            json={"deal_id": "deal-a1", "as_of_date": "2026-12-08"},
        )
        assert res_a.status_code == 200
        body = res_a.json()
        assert body["status"] == "action_required"
        assert body["permit_assessment"]["permit_number"] == "GP-2026-9910"
        assert body["permit_assessment"]["deadline"] == "2026-12-09"
        assert body["permit_assessment"]["blocker"] == "Missing erosion control bond receipt."
        assert body["county_email_draft"]["to"] == "grading@wakegov.com"
        assert body["county_email_draft"]["recipient_source_ref"] == "deal_note:n-1"
        assert body["policy_guidance"]["applied_sources"][0]["source_ref"] == "Wake County Grading SOP 2026 [knowledge_item:ki-7]"
        assert "https://permitportal.wake.gov/status" in body["permit_assessment"]["official_links"]
    finally:
        app.dependency_overrides.clear()

    # Org B attempting to access Org A's deal_id gets 404 (tenant isolation)
    app.dependency_overrides[get_current_user] = lambda: org_b_user
    try:
        res_b = client.post(
            "/api/permits/follow-through",
            json={"deal_id": "deal-a1", "as_of_date": "2026-12-08"},
        )
        assert res_b.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_confirm_action_reuses_actions_executor_and_blocks_disallowed(monkeypatch):
    from app.routes import permits as permits_route

    captured = {}

    def fake_execute_action(user, action):
        captured["org_id"] = user.org_id
        captured["action"] = action
        return {"ok": True, "result": "draft_saved", "document": {"id": "doc-1", "title": action["payload"]["title"]}}

    monkeypatch.setattr(permits_route, "execute_action", fake_execute_action)
    app.dependency_overrides[get_current_user] = lambda: _user(org_id="org-confirm")
    client = TestClient(app)
    try:
        ok_res = client.post(
            "/api/permits/confirm-action",
            json={
                "action": {
                    "type": "save_draft",
                    "payload": {
                        "deal_id": "deal-101",
                        "doc_type": "county_permit_email_draft",
                        "title": "Permit follow-up | #BP-2026-04182",
                        "body": "Hello Permitting Team...",
                    },
                }
            },
        )
        assert ok_res.status_code == 200
        assert ok_res.json()["result"] == "draft_saved"
        assert captured["org_id"] == "org-confirm"
        assert captured["action"]["type"] == "save_draft"

        bad_res = client.post(
            "/api/permits/confirm-action",
            json={"action": {"type": "move_stage", "payload": {"deal_id": "deal-101", "stage": "closing"}}},
        )
        assert bad_res.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_flagged_permits_endpoint_scopes_to_org(monkeypatch):
    def fake_q(sql, params=()):
        org_id = params[0]
        if "from deals d" in sql:
            assert org_id == "org-dev"
            return [
                {
                    "id": "deal-p1",
                    "title": "Pinehurst Phase 2",
                    "stage": "due_diligence",
                    "next_action": "Follow up on septic permit",
                    "next_action_due": date.today() + timedelta(days=2),
                    "property_address": "200 Pinehurst Way",
                    "property_county": "Moore",
                    "property_state": "NC",
                },
                {
                    "id": "deal-p2",
                    "title": "Marketing Outreach Only",
                    "stage": "opportunity",
                    "next_action": "Call seller",
                    "next_action_due": date.today() + timedelta(days=1),
                    "property_address": "10 Main St",
                    "property_county": "Moore",
                    "property_state": "NC",
                },
            ]
        if "from tasks" in sql:
            return []
        if "from notes" in sql:
            return [{"deal_id": "deal-p1", "body": "Septic permit note. Blocker: Soil perc test report missing."}]
        return []

    monkeypatch.setattr(pf, "q", fake_q)
    app.dependency_overrides[get_current_user] = lambda: _user(org_id="org-dev")
    client = TestClient(app)
    try:
        res = client.get("/api/permits/flagged?due_soon_days=7")
        assert res.status_code == 200
        payload = res.json()
        assert payload["skill"] == "developer_permit_followthrough"
        assert len(payload["items"]) == 1
        assert payload["items"][0]["deal_id"] == "deal-p1"
        assert payload["items"][0]["blocker"] == "Soil perc test report missing."
    finally:
        app.dependency_overrides.clear()


def test_coo_tool_schema_contract():
    tool = pf.PERMIT_FOLLOWTHROUGH_TOOL
    assert tool["name"] == "permit_followthrough"
    assert "input_schema" in tool
    assert "permit" in tool["input_schema"]["properties"]
    assert "deal_id" in tool["input_schema"]["properties"]
    assert "county_contact" in tool["input_schema"]["properties"]
    assert "policy_sources" in tool["input_schema"]["properties"]
