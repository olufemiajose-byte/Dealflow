import json
from uuid import uuid4

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.auth import issue_token
from backend.app.config import get_settings
from backend.app.routes import ai, documents, knowledge
from backend.app.services import coo, deal_review


NOTE = "Permit confirmation is pending. Require occupancy ≥ 90% before closing."


@pytest.fixture
def review_accounts():
    try:
        db = psycopg.connect(get_settings().database_url, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("database not reachable")

    orgs = []
    accounts = []
    try:
        for name in ("Review Team", "Other Team"):
            org_id, = db.execute(
                "insert into organizations (name) values (%s) returning id", (name,)
            ).fetchone()
            orgs.append(org_id)
            email = f"review-{uuid4()}@example.com"
            user_id, = db.execute(
                "insert into users (org_id, email, full_name) values (%s, %s, %s) returning id",
                (org_id, email, name),
            ).fetchone()
            accounts.append((org_id, user_id, {"Authorization": f"Bearer {issue_token(user_id, email)}"}))

        org_id, owner_id, _ = accounts[0]
        deal_id, = db.execute(
            """
            insert into deals (org_id, title, owner_user_id, next_action, next_action_due, value, score, probability)
            values (%s, 'Riverside', %s, 'Confirm permit status', current_date - 2, 4200000, 74, 0.62)
            returning id
            """,
            (org_id, owner_id),
        ).fetchone()
        note_id, = db.execute(
            "insert into notes (org_id, deal_id, body) values (%s, %s, %s) returning id",
            (org_id, deal_id, NOTE),
        ).fetchone()
        yield accounts, str(deal_id), str(note_id), db
    finally:
        for org_id in orgs:
            db.execute("delete from organizations where id = %s", (org_id,))
        db.close()


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(ai.router)
    app.include_router(documents.router)
    app.include_router(knowledge.router)
    with TestClient(app) as client:
        yield client


def test_chat_reviews_named_deal_without_a_checklist_and_proposes_save(client, review_accounts, monkeypatch):
    accounts, deal_id, _, db = review_accounts
    org_id, owner_id, headers = accounts[0]
    monkeypatch.setattr(deal_review, "ai_available", lambda: False)
    monkeypatch.setattr(deal_review, "complete", lambda *args, **kwargs: {"text": ""})
    db.execute(
        """
        insert into deals (org_id, owner_user_id, title)
        values (%s, %s, 'Riverside Flats East'), (%s, %s, 'Riverside Flats West'), (%s, %s, '112 Main Street')
        """,
        (org_id, owner_id, org_id, owner_id, org_id, owner_id),
    )
    body = {"messages": [{"role": "user", "content": "Review Riverside"}]}

    ambiguous = client.post("/api/ai/chat", headers=headers, json={
        "messages": [{"role": "user", "content": "Review Riverside Flats"}],
    }).json()
    assert "multiple matches" in ambiguous["message"]
    assert ambiguous["proposed_actions"] == []
    criteria = "Check the site access plan."
    clarified = client.post("/api/ai/chat", headers=headers, json={"messages": [
        {"role": "user", "content": f"Criteria: {criteria}"},
        {"role": "user", "content": "Review Riverside Flats"},
        {"role": "assistant", "content": ambiguous["message"]},
        {"role": "user", "content": "Riverside Flats West"},
    ]}).json()
    assert "Deal record summary · Riverside Flats West" in clarified["message"]
    assert f"[Review criteria]\n{criteria}" in clarified["proposed_actions"][0]["payload"]["body"]
    different_address = client.post("/api/ai/chat", headers=headers, json={
        "messages": [{"role": "user", "content": "Review 12 Main Street"}],
    }).json()
    assert "couldn't find that deal" in different_address["message"]
    assert different_address["proposed_actions"] == []
    other_firm = client.post("/api/ai/chat", headers=accounts[1][2], json=body).json()
    assert other_firm["proposed_actions"] == []
    assert NOTE not in other_firm["message"]

    reply = client.post("/api/ai/chat", headers=headers, json=body)
    assert reply.status_code == 200
    result = reply.json()
    assert "Deal record summary · Riverside" in result["message"]
    assert NOTE in result["message"]
    assert result["sources"] == ["Deal record", "Note 1"]
    action, = result["proposed_actions"]
    assert action["payload"]["deal_id"] == deal_id
    assert db.execute("select id from documents where deal_id = %s", (deal_id,)).fetchone() is None

    saved = client.post("/api/ai/execute", headers=headers, json={"action": action})
    assert saved.status_code == 200
    document_id = saved.json()["document"]["id"]
    doc_body, = db.execute("select body from documents where id = %s", (document_id,)).fetchone()
    assert "## Source records" in doc_body
    assert NOTE in doc_body


def test_chat_routes_review_requests_from_model_to_the_skill(client, review_accounts, monkeypatch):
    accounts, deal_id, _, db = review_accounts
    headers = accounts[0][2]
    db.execute("update deals set status = 'won', stage = 'closed_won' where id = %s", (deal_id,))
    criteria = "Confirm permit status before closing."
    monkeypatch.setattr(coo, "ai_available", lambda: True)
    monkeypatch.setattr(deal_review, "ai_available", lambda: True)

    def route(org_id, user_id, *, tools, messages, system, **kwargs):
        assert any(tool["name"] == "review_deal" for tool in tools)
        assert messages[0]["content"] == f"Only advance if we can {criteria.lower()}"
        if org_id == str(accounts[0][0]):
            assert f"The current request matched deal ID {deal_id}." in system
        return {
            "text": "",
            "tool_calls": [
                {"name": "review_deal", "input": {"deal_id": deal_id, "criteria": criteria}},
                {"name": "create_task", "input": {"deal_id": deal_id, "title": "Follow up on permit"}},
            ],
        }

    def draft(*args, messages, **kwargs):
        evidence = json.loads(messages[0]["content"])
        assert evidence["Review criteria"] == criteria
        assert evidence["Note 1"]["excerpt"] == NOTE
        return {"text": "Hold for permit confirmation. [Note 1]"}

    monkeypatch.setattr(coo, "complete", route)
    monkeypatch.setattr(deal_review, "complete", draft)
    body = {"messages": [
        {"role": "user", "content": f"Only advance if we can {criteria.lower()}"},
        {"role": "assistant", "content": "Which deal should I review?"},
        {"role": "user", "content": "Review Riverside"},
    ]}
    reply = client.post("/api/ai/chat", headers=headers, json=body).json()
    assert "Hold for permit confirmation. [Note 1]" in reply["message"]
    assert "Review criteria" in reply["sources"]
    save, task = reply["proposed_actions"]
    assert save["payload"]["deal_id"] == deal_id
    assert task["type"] == "create_task"
    assert task["payload"]["title"] == "Follow up on permit"
    other_firm = client.post("/api/ai/chat", headers=accounts[1][2], json=body).json()
    assert other_firm["proposed_actions"] == []
    assert "couldn't find that deal" in other_firm["message"]


@pytest.mark.parametrize(("fragment", "choice", "other_title"), [
    ("Lot #", "Lot #12", "12"),
    ("Review Parcel", "Review Parcel 1", "Parcel 1"),
])
def test_chat_clarification_keeps_titles_as_written(
    client, review_accounts, monkeypatch, fragment, choice, other_title,
):
    accounts, _, _, db = review_accounts
    org_id, owner_id, headers = accounts[0]
    monkeypatch.setattr(deal_review, "ai_available", lambda: False)
    monkeypatch.setattr(deal_review, "complete", lambda *args, **kwargs: {"text": ""})
    chosen_id, = db.execute(
        "insert into deals (org_id, owner_user_id, title) values (%s, %s, %s) returning id",
        (org_id, owner_id, choice),
    ).fetchone()
    db.execute(
        "insert into deals (org_id, owner_user_id, title) values (%s, %s, %s), (%s, %s, %s)",
        (org_id, owner_id, f"{fragment} 123", org_id, owner_id, other_title),
    )
    request = {"role": "user", "content": f"Review {fragment}"}
    first = client.post("/api/ai/chat", headers=headers, json={"messages": [request]}).json()
    assert "multiple matches" in first["message"]
    reply = client.post("/api/ai/chat", headers=headers, json={"messages": [
        request,
        {"role": "assistant", "content": first["message"]},
        {"role": "user", "content": choice},
    ]}).json()
    assert reply["proposed_actions"][0]["payload"]["deal_id"] == str(chosen_id)


def test_review_and_save_are_separate_and_tenant_scoped(client, review_accounts, monkeypatch):
    accounts, deal_id, note_id, db = review_accounts
    org_id, user_id, headers = accounts[0]

    def draft(org, user, *, system, messages, max_tokens):
        assert (org, user) == (str(org_id), str(user_id))
        assert "evidence" in system
        assert max_tokens == 800
        context = json.loads(messages[0]["content"])
        assert context["Deal record"]["title"] == "Riverside"
        assert context["Deal record"]["value"] == "4200000"
        assert context["Deal record"]["score"] == 74
        assert context["Deal record"]["probability"] == "0.62"
        assert context["Note 1"]["excerpt"] == NOTE
        assert context["Review criteria"] == "Confirm the permit before committee review."
        return {"text": "Hold for permit confirmation. [Note 1]"}

    monkeypatch.setattr(deal_review, "complete", draft)
    path = "/api/ai/skills/deal-review"
    body = {"deal_id": deal_id, "criteria": " Confirm the permit before committee review. "}
    assert client.post(path, json=body).status_code == 401
    assert client.post(path, headers=accounts[1][2], json=body).status_code == 404
    response = client.post(path, headers=headers, json=body)
    assert response.status_code == 200
    review = response.json()
    assert review["mode"] == "ai"
    due, = db.execute("select next_action_due from deals where id = %s", (deal_id,)).fetchone()
    assert "Status: active." in review["document_body"]
    assert f"Owner: Review Team\nNext action: Confirm permit status\nNext action due: {due}" in review["document_body"]
    assert {"label": "Note 1", "target": f"deal-note-{note_id}"} in review["sources"]
    assert f"(note {note_id})\n{NOTE}" in review["document_body"]
    assert "[Review criteria]\nConfirm the permit before committee review." in review["document_body"]
    assert db.execute("select id from documents where deal_id = %s", (deal_id,)).fetchone() is None

    saved = client.post(
        "/api/ai/execute",
        headers=headers,
        json={"action": {"type": "save_draft", "payload": {
            "deal_id": deal_id, "title": "Riverside – South review", "doc_type": "deal_review", "body": review["document_body"],
        }}},
    )
    assert saved.status_code == 200
    assert db.execute("select body from documents where deal_id = %s", (deal_id,)).fetchone() == (review["document_body"],)
    document_id = saved.json()["document"]["id"]
    pdf = client.get(f"/api/documents/{document_id}/pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert b"<2265>" in pdf.content  # The embedded font maps a glyph to ≥.
    assert "filename*=UTF-8''Riverside%20%E2%80%93%20South%20review.pdf" in pdf.headers["Content-Disposition"]


def test_unavailable_model_returns_a_labeled_record_summary(client, review_accounts, monkeypatch):
    accounts, deal_id, _, _ = review_accounts
    monkeypatch.setattr(deal_review, "complete", lambda *args, **kwargs: {"text": ""})
    response = client.post(
        "/api/ai/skills/deal-review",
        headers=accounts[0][2],
        json={"deal_id": deal_id},
    )
    assert response.status_code == 200
    review = response.json()
    assert review["mode"] == "record_summary"
    assert "Confirm permit status" in review["brief"]
    assert "was due" in review["brief"]
    assert "Start with the recorded next action and open issues" in review["brief"]


def test_review_uses_the_selected_firm_criteria_and_preserves_the_source(client, review_accounts, monkeypatch):
    accounts, deal_id, _, _ = review_accounts
    headers = accounts[0][2]
    saved_text = "Require occupancy ≥ 90% and an independently verified rent roll."
    deal_specific_text = "Confirm the permit before committee review."

    def add_knowledge(kind, content, account_headers=headers):
        response = client.post("/api/knowledge", headers=account_headers, json={
            "kind": kind, "source_ref": "Acquisition checklist", "content": content,
        })
        assert response.status_code == 201
        return response.json()["id"]

    criteria_id = add_knowledge("criteria", saved_text)
    other_org_id = add_knowledge("criteria", "Other firm's criteria", accounts[1][2])
    document_id = add_knowledge("document", "Other knowledge in the same firm")
    oversized_id = add_knowledge("criteria", "x" * (deal_review.MAX_SAVED_CRITERIA_LENGTH + 1))
    blank_id = add_knowledge("criteria", " \t\n")
    path = "/api/ai/skills/deal-review"
    body = {"deal_id": deal_id, "criteria": deal_specific_text}

    assert client.get(f"{path}/criteria").status_code == 401
    options = client.get(f"{path}/criteria", headers=headers)
    assert options.status_code == 200
    assert [option["id"] for option in options.json()] == [criteria_id]
    knowledge_items = client.get("/api/knowledge?kind=criteria", headers=headers).json()
    assert {item["id"] for item in knowledge_items} == {criteria_id, oversized_id, blank_id}

    def draft(org, user, *, system, messages, max_tokens):
        context = json.loads(messages[0]["content"])
        assert context["Saved criteria"] == saved_text
        assert context["Review criteria"] == deal_specific_text
        return {"text": ""}

    monkeypatch.setattr(deal_review, "complete", draft)
    for unavailable_id in (other_org_id, document_id):
        assert client.post(path, headers=headers, json={**body, "criteria_id": unavailable_id}).status_code == 404
    assert client.post(path, headers=headers, json={**body, "criteria_id": oversized_id}).status_code == 422

    response = client.post(path, headers=headers, json={**body, "criteria_id": criteria_id})
    assert response.status_code == 200
    review = response.json()
    assert "[Saved criteria] [Review criteria]" in review["brief"]
    assert f"[Saved criteria] Acquisition checklist (knowledge item {criteria_id})\n{saved_text}" in review["document_body"]
    assert f"[Review criteria]\n{deal_specific_text}" in review["document_body"]
    assert {
        "label": "Saved criteria", "target": "deal-review-saved-criteria", "content": saved_text,
    } in review["sources"]
