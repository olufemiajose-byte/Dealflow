"""One executor for every confirmed write.

Briefing one-click actions and COO chat proposals both land here. Every write
is explicit, org-scoped, validated, and logged. The AI proposes; the user
confirms; this module commits.
"""
from datetime import date, timedelta

from fastapi import HTTPException

from ..auth import CurrentUser
from ..db import q1, execute, log_activity


def execute_action(user: CurrentUser, action: dict) -> dict:
    a_type = action.get("type")
    payload = action.get("payload") or {}
    org_id = user.org_id

    if a_type == "create_task":
        deal_id = payload.get("deal_id")
        if deal_id and not q1("select id from deals where id = %s and org_id = %s", (deal_id, org_id)):
            raise HTTPException(404, "Deal not found")
        due = date.today() + timedelta(days=int(payload.get("due_in_days", 0)))
        task = q1(
            "insert into tasks (org_id, deal_id, title, due_date, assigned_user_id, source) values (%s, %s, %s, %s, %s, 'ai') returning *",
            (org_id, deal_id, payload.get("title", "Untitled task")[:300], due, user.id),
        )
        log_activity(org_id, "ai_action", f"Task created from briefing: {task['title']}", deal_id=deal_id, created_by=user.id)
        return {"ok": True, "result": "task_created", "task": task}

    if a_type == "complete_task":
        n = execute(
            "update tasks set done = true where id = %s and org_id = %s",
            (payload.get("task_id"), org_id),
        )
        if not n:
            raise HTTPException(404, "Task not found")
        return {"ok": True, "result": "task_completed"}

    if a_type == "set_next_action":
        deal_id = payload.get("deal_id")
        next_action = payload.get("next_action", "Review and set the play")
        due = date.today() + timedelta(days=int(payload.get("due_in_days", 1)))
        deal = q1(
            "update deals set next_action = %s, next_action_due = %s where id = %s and org_id = %s returning *",
            (next_action[:500], due, deal_id, org_id),
        )
        if not deal:
            raise HTTPException(404, "Deal not found")
        log_activity(org_id, "ai_action", f"Next action set: {next_action}", deal_id=deal_id, created_by=user.id)
        return {"ok": True, "result": "next_action_set", "deal": deal}

    if a_type == "move_stage":
        from ..schemas import STAGES
        from .automations import on_stage_entered
        stage = payload.get("stage")
        if stage not in STAGES:
            raise HTTPException(422, "Unknown stage")
        deal = q1("select * from deals where id = %s and org_id = %s", (payload.get("deal_id"), org_id))
        if not deal:
            raise HTTPException(404, "Deal not found")
        status = {"closed_won": "won", "closed_lost": "lost", "filtered_out": "filtered"}.get(stage, "active")
        deal = q1(
            "update deals set stage = %s, status = %s where id = %s and org_id = %s returning *",
            (stage, status, deal["id"], org_id),
        )
        on_stage_entered(org_id, deal, stage, user.id)
        if payload.get("event_id"):
            execute("update watch_rule_events set resolved_at = now() where id = %s and org_id = %s", (payload["event_id"], org_id))
        return {"ok": True, "result": "stage_moved", "deal": deal}

    if a_type == "add_to_pipeline":
        prop = q1("select * from properties where id = %s and org_id = %s", (payload.get("property_id"), org_id))
        if not prop:
            raise HTTPException(404, "Property not found")
        title = payload.get("title") or prop.get("address") or f"{prop.get('county')} parcel"
        deal = q1(
            """
            insert into deals (org_id, title, role_context, pillar, stage, property_id, next_action, next_action_due, owner_user_id, source_channel)
            values (%s, %s, %s, 'acquire', 'opportunity', %s, 'Underwrite and set offer target', current_date + 1, %s, %s)
            returning *
            """,
            (org_id, title[:300], user.role_key, prop["id"], user.id, payload.get("source_channel", "map")),
        )
        log_activity(org_id, "ai_action", f"Added to pipeline from property record: {title}", deal_id=deal["id"], created_by=user.id)
        return {"ok": True, "result": "deal_created", "deal": deal}

    if a_type == "generate_document":
        from .documents import generate_document
        template = None
        if payload.get("template_id"):
            template = q1(
                "select * from document_templates where id = %s and (org_id is null or org_id = %s)",
                (payload["template_id"], org_id),
            )
        elif payload.get("template_key"):
            template = q1(
                "select * from document_templates where doc_type = %s and (org_id is null or org_id = %s) order by org_id nulls last limit 1",
                (payload["template_key"], org_id),
            )
        if not template:
            raise HTTPException(404, "Template not found")
        if not q1("select id from deals where id = %s and org_id = %s", (payload.get("deal_id"), org_id)):
            raise HTTPException(404, "Deal not found")
        doc = generate_document(org_id, payload["deal_id"], template, created_by=user.id)
        return {"ok": True, "result": "document_generated", "document": {k: doc[k] for k in ("id", "title", "doc_type")}}

    if a_type == "save_draft":
        deal_id = payload.get("deal_id")
        if deal_id and not q1("select id from deals where id = %s and org_id = %s", (deal_id, org_id)):
            raise HTTPException(404, "Deal not found")
        doc = q1(
            "insert into documents (org_id, deal_id, doc_type, title, body, generated, template_key) values (%s, %s, %s, %s, %s, true, 'ai_draft') returning id, title",
            (org_id, deal_id, payload.get("doc_type", "email_draft"), payload.get("title", "AI draft")[:200], payload.get("body", "")),
        )
        log_activity(org_id, "ai_action", f"Draft saved to deal: {doc['title']}", deal_id=deal_id, created_by=user.id)
        return {"ok": True, "result": "draft_saved", "document": doc}

    if a_type == "log_contact_touch":
        contact_id = payload.get("contact_id")
        n = execute(
            "update contacts set last_contacted_at = now() where id = %s and org_id = %s",
            (contact_id, org_id),
        )
        if not n:
            raise HTTPException(404, "Contact not found")
        log_activity(org_id, payload.get("channel", "call"), payload.get("summary", "Contact touched"), contact_id=contact_id, created_by=user.id)
        execute(
            "update watch_rule_events set resolved_at = now() where org_id = %s and contact_id = %s and rule_key = 'contact_gap' and resolved_at is null",
            (org_id, contact_id),
        )
        return {"ok": True, "result": "touch_logged"}

    if a_type == "resolve_event":
        execute(
            "update watch_rule_events set resolved_at = now() where id = %s and org_id = %s",
            (payload.get("event_id"), org_id),
        )
        return {"ok": True, "result": "event_resolved"}

    if a_type == "record_correction":
        from .knowledge import record_correction
        record_correction(org_id, payload.get("original", ""), payload.get("correction", ""), payload.get("context", ""))
        return {"ok": True, "result": "correction_recorded"}

    if a_type in ("view_deal", "view_contact", "view"):
        return {"ok": True, "result": "navigation", "payload": payload}

    raise HTTPException(422, f"Unknown action type {a_type}")
