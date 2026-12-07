"""Tests for COO chat follow-up context retention, grounded operator responses, and logged actions."""
from datetime import date, timedelta
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.auth import CurrentUser, get_current_user
from app.main import app
from app.services import actions as actions_svc
from app.services import coo


def _fake_user() -> CurrentUser:
    return CurrentUser(
        id="user-1",
        org_id="org-1",
        email="ops@example.com",
        full_name="Managing Partner",
        role_key="land_investor",
    )


def test_normalize_messages_retains_prior_assistant_answers():
    raw = [
        {"role": "assistant", "content": "Static intro greeting"},
        {"role": "user", "content": "Which deals are stalled?"},
        {"role": "assistant", "content": "Oakridge Industrial is missing a next action."},
        {"role": "user", "content": "Draft a decision brief for it."},
    ]
    out = coo.normalize_messages(raw)
    assert out == [
        {"role": "user", "content": "Which deals are stalled?"},
        {"role": "assistant", "content": "Oakridge Industrial is missing a next action."},
        {"role": "user", "content": "Draft a decision brief for it."},
    ]


def test_live_coo_chat_forwards_prior_assistant_context():
    captured = {}

    def fake_complete(org_id, user_id, system, messages, tier, max_tokens, tools):
        captured["messages"] = messages
        return {"text": "Follow-up grounded in Oakridge Industrial.", "tool_calls": [], "stop_reason": "end_turn", "mock": False}

    messages = [
        {"role": "user", "content": "Identify stalled decisions."},
        {"role": "assistant", "content": "Oakridge Industrial is stalled in due_diligence."},
        {"role": "user", "content": "What is the next step for that deal?"},
    ]
    with (
        patch.object(coo, "ai_available", return_value=True),
        patch.object(coo, "q1", return_value={"role_key": "land_investor"}),
        patch.object(coo, "q", return_value=[]),
        patch.object(coo, "context_block", return_value=""),
        patch.object(coo, "complete", side_effect=fake_complete),
    ):
        res = coo.chat("org-1", "user-1", messages)

    assert res["message"] == "Follow-up grounded in Oakridge Industrial."
    assert len(captured["messages"]) == 3
    assert captured["messages"][1] == {
        "role": "assistant",
        "content": "Oakridge Industrial is stalled in due_diligence.",
    }


def test_grounded_stalled_decisions_proposes_real_deal_action():
    today = date.today()
    deals = [
        {
            "id": "deal-stalled-1",
            "title": "Cedar Ridge 42ac",
            "stage": "due_diligence",
            "score": 84,
            "probability": 0.65,
            "value": 1250000,
            "next_action": None,
            "next_action_due": None,
            "owner": "Managing Partner",
        },
        {
            "id": "deal-healthy-2",
            "title": "Mesa Logistics Park",
            "stage": "offer",
            "score": 78,
            "probability": 0.5,
            "value": 3400000,
            "next_action": "Confirm lender term sheet",
            "next_action_due": today + timedelta(days=3),
            "owner": "Managing Partner",
        },
    ]

    with (
        patch.object(coo, "ai_available", return_value=False),
        patch.object(coo, "q", return_value=deals),
        patch.object(coo, "q1", side_effect=[{"role_key": "land_investor"}, {"n": 2}]),
    ):
        res = coo.chat("org-1", "user-1", [{"role": "user", "content": "Identify stalled decisions in my pipeline."}])

    assert "Cedar Ridge 42ac" in res["message"]
    assert "Mesa Logistics Park" not in res["message"]
    assert len(res["proposed_actions"]) == 1
    action = res["proposed_actions"][0]
    assert action["type"] == "set_next_action"
    assert action["payload"]["deal_id"] == "deal-stalled-1"


def test_grounded_decision_brief_uses_prior_assistant_follow_up_context():
    today = date.today()
    deals = [
        {
            "id": "deal-1",
            "title": "Cedar Ridge 42ac",
            "stage": "due_diligence",
            "score": 84,
            "probability": 0.65,
            "value": 1250000,
            "next_action": None,
            "next_action_due": None,
            "owner": "Managing Partner",
        },
        {
            "id": "deal-2",
            "title": "Oakridge Industrial",
            "stage": "negotiation",
            "score": 90,
            "probability": 0.75,
            "value": 4800000,
            "next_action": "Review seller counter",
            "next_action_due": today + timedelta(days=2),
            "owner": "Managing Partner",
        },
    ]
    conversation = [
        {"role": "user", "content": "What is our largest active deal?"},
        {"role": "assistant", "content": "Oakridge Industrial is your largest active deal at $4,800,000."},
        {"role": "user", "content": "Draft a decision brief for it."},
    ]

    with (
        patch.object(coo, "ai_available", return_value=False),
        patch.object(coo, "q", return_value=deals),
        patch.object(coo, "q1", side_effect=[{"role_key": "land_investor"}, {"n": 1}]),
    ):
        res = coo.chat("org-1", "user-1", conversation)

    assert "Decision Brief: Oakridge Industrial" in res["message"]
    assert len(res["proposed_actions"]) == 1
    action = res["proposed_actions"][0]
    assert action["type"] == "save_draft"
    assert action["payload"]["deal_id"] == "deal-2"
    assert action["payload"]["doc_type"] == "decision_brief"


def test_grounded_empty_pipeline_never_fabricates_deals():
    with (
        patch.object(coo, "ai_available", return_value=False),
        patch.object(coo, "q", return_value=[]),
        patch.object(coo, "q1", side_effect=[{"role_key": "land_investor"}, {"n": 0}]),
    ):
        res = coo.chat("org-1", "user-1", [{"role": "user", "content": "Draft a decision brief."}])

    assert res["proposed_actions"] == []
    assert "empty" in res["message"].lower()


def test_ai_execute_endpoint_commits_and_logs_action():
    logged = []

    def fake_log(org_id, kind, summary, deal_id=None, created_by=None, **kwargs):
        logged.append((org_id, kind, summary, deal_id, created_by))

    app.dependency_overrides[get_current_user] = _fake_user
    try:
        client = TestClient(app)
        with (
            patch.object(actions_svc, "q1", return_value={"id": "deal-1", "title": "Cedar Ridge 42ac"}),
            patch.object(actions_svc, "log_activity", side_effect=fake_log),
        ):
            resp = client.post(
                "/api/ai/execute",
                json={
                    "action": {
                        "type": "set_next_action",
                        "payload": {
                            "deal_id": "deal-1",
                            "next_action": "Confirm title clearance deadline",
                            "due_in_days": 1,
                        },
                    }
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    assert resp.json()["result"] == "next_action_set"
    assert len(logged) == 1
    assert logged[0][1] == "ai_action"
    assert "Confirm title clearance deadline" in logged[0][2]


def test_decision_brief_starter_prompt_drafts_brief_even_when_mentioning_stalled():
    deals = [
        {
            "id": "deal-1",
            "title": "Cedar Ridge",
            "stage": "due_diligence",
            "score": 80,
            "probability": 0.6,
            "value": 1000000,
            "next_action": None,
            "next_action_due": None,
            "owner": "Managing Partner",
        }
    ]
    starter_prompt = (
        "Draft a decision brief grounded in my current pipeline data covering "
        "active exposure, stalled decisions, and recommended actions."
    )
    with (
        patch.object(coo, "ai_available", return_value=False),
        patch.object(coo, "q", return_value=deals),
        patch.object(coo, "q1", side_effect=[{"role_key": "land_investor"}, {"n": 0}]),
    ):
        res = coo.chat("org-1", "user-1", [{"role": "user", "content": starter_prompt}])

    assert "Decision Brief: Cedar Ridge" in res["message"]
    assert res["proposed_actions"][0]["type"] == "save_draft"


def test_overlapping_deal_names_prefer_longest_match():
    deals = [
        {
            "id": "deal-short",
            "title": "Cedar Ridge",
            "stage": "offer",
            "score": 70,
            "probability": 0.5,
            "value": 900000,
            "next_action": None,
            "next_action_due": None,
            "owner": "Managing Partner",
        },
        {
            "id": "deal-long",
            "title": "Cedar Ridge Phase II",
            "stage": "negotiation",
            "score": 85,
            "probability": 0.7,
            "value": 2400000,
            "next_action": None,
            "next_action_due": None,
            "owner": "Managing Partner",
        },
    ]
    with (
        patch.object(coo, "ai_available", return_value=False),
        patch.object(coo, "q", return_value=deals),
        patch.object(coo, "q1", side_effect=[{"role_key": "land_investor"}, {"n": 0}]),
    ):
        res = coo.chat("org-1", "user-1", [{"role": "user", "content": "Draft a decision brief for Cedar Ridge Phase II."}])

    assert "Decision Brief: Cedar Ridge Phase II" in res["message"]
    assert res["proposed_actions"][0]["payload"]["deal_id"] == "deal-long"


def test_next_step_starter_targets_highest_priority_over_previous_deal():
    today = date.today()
    deals = [
        {
            "id": "deal-stalled",
            "title": "Harbor Industrial",
            "stage": "closing",
            "score": 92,
            "probability": 0.85,
            "value": 5200000,
            "next_action": None,
            "next_action_due": None,
            "owner": "Managing Partner",
        },
        {
            "id": "deal-healthy",
            "title": "Oakridge Industrial",
            "stage": "offer",
            "score": 75,
            "probability": 0.5,
            "value": 1800000,
            "next_action": "Follow up Friday",
            "next_action_due": today + timedelta(days=4),
            "owner": "Managing Partner",
        },
    ]
    conversation = [
        {"role": "user", "content": "Tell me about Oakridge Industrial."},
        {"role": "assistant", "content": "Oakridge Industrial is in offer stage."},
        {
            "role": "user",
            "content": "Review my highest-priority active deal from current pipeline data and propose the next step to move it forward.",
        },
    ]
    with (
        patch.object(coo, "ai_available", return_value=False),
        patch.object(coo, "q", return_value=deals),
        patch.object(coo, "q1", side_effect=[{"role_key": "land_investor"}, {"n": 0}]),
    ):
        res = coo.chat("org-1", "user-1", conversation)

    assert "Harbor Industrial" in res["message"]
    assert res["proposed_actions"][0]["payload"]["deal_id"] == "deal-stalled"

