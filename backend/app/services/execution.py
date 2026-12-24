"""Approval-gated execution and verification. Consequential writes never skip approval."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import HTTPException

from ..db import q1, execute, jsonb
from .actions import execute_action
from .audit import record
from .investigation import get_investigation


def decide_approval(user, approval_id: str, decision: str) -> dict:
    if decision not in ("approved", "rejected"):
        raise HTTPException(422, "Decision must be approved or rejected")
    approval = q1("select * from approvals where id = %s and org_id = %s", (approval_id, user.org_id))
    if not approval:
        raise HTTPException(404, "Approval not found")
    if approval["status"] != "pending":
        raise HTTPException(409, "This approval is already decided")
    execute(
        "update approvals set status = %s, decided_by = %s, decided_at = now() where id = %s and org_id = %s",
        (decision, user.id, approval_id, user.org_id),
    )
    record(user.org_id, user.id, f"approval.{decision}", {"approval_id": approval_id})
    if decision == "rejected":
        if approval.get("recommendation_id"):
            execute(
                "update recommendations set status = 'rejected' where id = %s and org_id = %s",
                (approval["recommendation_id"], user.org_id),
            )
        return q1("select * from approvals where id = %s", (approval_id,))
    return execute_approved(user, approval_id)


def execute_approved(user, approval_id: str) -> dict:
    approval = q1("select * from approvals where id = %s and org_id = %s", (approval_id, user.org_id))
    if not approval:
        raise HTTPException(404, "Approval not found")
    if approval["status"] != "approved":
        raise HTTPException(403, "Consequential actions require approval before execution")
    existing = q1("select * from executions where approval_id = %s and org_id = %s", (approval_id, user.org_id))
    if existing:
        return existing

    payload = approval.get("action_payload") or {}
    result: dict = {"ok": False}
    status = "failed"
    try:
        if approval["action_type"] == "set_next_action":
            result = execute_action(user, {
                "type": "set_next_action",
                "payload": {
                    "deal_id": payload["deal_id"],
                    "next_action": payload["next_action"],
                    "due_in_days": payload.get("due_in_days", 1),
                },
            })
            status = "completed"
        elif approval["action_type"] == "create_task":
            result = execute_action(user, {
                "type": "create_task",
                "payload": {
                    "title": payload.get("title") or "Prepared intervention",
                    "due_in_days": payload.get("due_in_days", 2),
                    "deal_id": payload.get("deal_id"),
                },
            })
            status = "completed"
        else:
            result = {"ok": False, "error": "Unsupported action type"}
            status = "blocked"
    except Exception as exc:
        result = {"ok": False, "error": str(exc)}
        status = "failed"

    row = q1(
        """
        insert into executions (org_id, approval_id, recommendation_id, status, result)
        values (%s, %s, %s, %s, %s) returning *
        """,
        (user.org_id, approval_id, approval.get("recommendation_id"), status, jsonb(result)),
    )
    if approval.get("recommendation_id"):
        execute(
            "update recommendations set status = %s where id = %s and org_id = %s",
            ("executed" if status == "completed" else status, approval["recommendation_id"], user.org_id),
        )
    record(user.org_id, user.id, "execution.recorded", {
        "execution_id": str(row["id"]),
        "status": status,
        "actor": user.id,
        "scope": approval.get("scope"),
        "result": result,
    })
    if status == "completed":
        rec = q1("select investigation_id from recommendations where id = %s", (approval.get("recommendation_id"),)) if approval.get("recommendation_id") else None
        q1(
            """
            insert into outcomes (org_id, investigation_id, execution_id, metric, baseline, measured, attribution, notes)
            values (%s, %s, %s, 'pending_verification', 0, null, 'scheduled', %s) returning id
            """,
            (user.org_id, rec["investigation_id"] if rec else None, str(row["id"]),
             "Verification and outcome measurement scheduled. Mark verified after the measured result is known."),
        )
        execute(
            "update executions set verified = false, verification_notes = %s where id = %s",
            ("Verification scheduled. Mark verified with the measured dollar impact.", row["id"]),
        )
        row = q1("select * from executions where id = %s", (row["id"],))
    return row


def verify_execution(org_id: str, execution_id: str, measured_impact: float | None = None, actor_id: str | None = None) -> dict:
    execution = q1("select * from executions where id = %s and org_id = %s", (execution_id, org_id))
    if not execution:
        raise HTTPException(404, "Execution not found")
    approval = q1("select * from approvals where id = %s", (execution["approval_id"],)) if execution.get("approval_id") else None
    verified = False
    notes = "Verification could not confirm the write."
    if approval and approval["action_type"] == "set_next_action" and execution["status"] == "completed":
        deal_id = (approval.get("action_payload") or {}).get("deal_id")
        deal = q1("select next_action, next_action_due from deals where id = %s and org_id = %s", (deal_id, org_id))
        verified = bool(deal and deal.get("next_action") and deal.get("next_action_due"))
        notes = "Deal now carries a next action and due date." if verified else "Deal heartbeat is still incomplete."
        if verified and execution.get("recommendation_id"):
            rec = q1("select investigation_id from recommendations where id = %s", (execution["recommendation_id"],))
            q1(
                """
                insert into outcomes (org_id, investigation_id, execution_id, metric, baseline, measured, attribution, notes)
                values (%s, %s, %s, 'heartbeat_complete', 0, 1, 'verified_write', %s) returning id
                """,
                (org_id, rec["investigation_id"] if rec else None, execution_id, notes),
            )
    elif approval and approval["action_type"] == "create_task" and execution["status"] == "completed":
        title = (approval.get("action_payload") or {}).get("title")
        task = q1(
            "select id from tasks where org_id = %s and title = %s order by created_at desc limit 1",
            (org_id, title),
        )
        verified = bool(task)
        notes = "Workspace task is present." if verified else "Prepared task was not found after execution."
        if verified and execution.get("recommendation_id"):
            rec = q1("select investigation_id from recommendations where id = %s", (execution["recommendation_id"],))
            q1(
                """
                insert into outcomes (org_id, investigation_id, execution_id, metric, baseline, measured, attribution, notes)
                values (%s, %s, %s, 'measured_dollar_impact', 0, %s, 'owner_verified', %s) returning id
                """,
                (org_id, rec["investigation_id"] if rec else None, execution_id, measured_impact, notes),
            )
    if measured_impact is not None:
        notes = f"{notes} Measured impact: ${float(measured_impact):,.0f}."
        verified = True if execution["status"] == "completed" else verified
    execute(
        "update executions set verified = %s, verification_notes = %s, verified_at = now() where id = %s and org_id = %s",
        (verified, notes, execution_id, org_id),
    )
    record(org_id, actor_id, "execution.verified", {"execution_id": execution_id, "verified": verified, "measured_impact": measured_impact})
    return q1("select * from executions where id = %s", (execution_id,))


def list_work(org_id: str) -> dict:
    from .connectors import workspace_data_mode
    investigations = q_safe("select * from investigations where org_id = %s order by created_at desc limit 30", org_id)
    if workspace_data_mode(org_id) == "sample":
        investigations = [row for row in investigations if row.get("data_mode") == "sample" or row.get("binding_constraint") == "mobile_funnel_dropoff"]
    from .routines import ensure_routines
    from .proactivity import snapshot as proactivity_snapshot
    return {
        "investigations": investigations,
        "approvals": q_safe("select * from approvals where org_id = %s order by created_at desc limit 30", org_id),
        "executions": q_safe("select * from executions where org_id = %s order by created_at desc limit 30", org_id),
        "outcomes": q_safe("select * from outcomes where org_id = %s order by measured_at desc limit 30", org_id),
        "audit": q_safe("select * from audit_events where org_id = %s order by created_at desc limit 40", org_id),
        "routines": ensure_routines(org_id),
        "proactivity": proactivity_snapshot(org_id),
    }


def q_safe(sql: str, org_id: str):
    from ..db import q
    return q(sql, (org_id,))
