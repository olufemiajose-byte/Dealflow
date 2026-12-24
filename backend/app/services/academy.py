"""Executable strategy library. Every playbook can run on the member's business."""
from __future__ import annotations

from ..db import q, q1, jsonb
from .investigation import run_investigation
from .memory import list_facts

PLAYBOOKS = [
    {
        "id": "find_constraint",
        "title": "Find the binding constraint",
        "category": "CEO strategy",
        "summary": "Compare required performance with actual results and rank competing explanations.",
        "prerequisites": ["Company records or a completed discovery profile"],
        "permissions": ["read company records", "write requires approval"],
        "outputs": ["Investigation", "competing hypotheses", "prepared intervention"],
        "measurement": "Whether the named constraint moved after the review date",
        "capability": "strategy",
    },
    {
        "id": "improve_profit",
        "title": "Improve profit",
        "category": "CFO cash and capital",
        "summary": "Separate revenue, gross profit, operating profit, and cash. Do not invent margin without finance data.",
        "prerequisites": ["Accounting or a labeled sample finance baseline"],
        "permissions": ["read finance when connected"],
        "outputs": ["Profit investigation", "missing finance sources"],
        "measurement": "Gross profit and collected cash after the intervention",
        "capability": "finance",
    },
    {
        "id": "recover_revenue",
        "title": "Recover revenue already in the company",
        "category": "CRO sales",
        "summary": "Look for stalled, unvalued, or idle opportunities before recommending more acquisition spend.",
        "prerequisites": ["Opportunity or contact records"],
        "permissions": ["read CRM"],
        "outputs": ["Idle opportunity list", "quantified exposure"],
        "measurement": "Recovered opportunities with a dated next action",
        "capability": "sales",
    },
    {
        "id": "audit_marketing",
        "title": "Audit marketing and the funnel",
        "category": "CMO acquisition",
        "summary": "Reconcile demand, ads, website, and collected revenue. Private ads stay unavailable until authorized.",
        "prerequisites": ["Public website or connected analytics"],
        "permissions": ["public web read", "ads read when connected"],
        "outputs": ["Funnel investigation", "competing causes"],
        "measurement": "Qualified applications and collected revenue",
        "capability": "marketing",
    },
    {
        "id": "audit_sales",
        "title": "Audit sales follow-through",
        "category": "CRO sales",
        "summary": "Inspect stage aging, missing next actions, and owner coverage.",
        "prerequisites": ["Opportunity records"],
        "permissions": ["read CRM"],
        "outputs": ["Sales investigation"],
        "measurement": "Open opportunities with a current next action",
        "capability": "sales",
    },
    {
        "id": "forecast_cash",
        "title": "Build a 13-week cash forecast",
        "category": "CFO cash and capital",
        "summary": "Build a rolling cash view from connected sources. If accounting is not connected, the run reports the gap instead of inventing a forecast.",
        "prerequisites": ["Accounting or payment connection for a numeric forecast"],
        "permissions": ["read finance when connected"],
        "outputs": ["Cash readiness report"],
        "measurement": "Forecast vs actuals once finance is connected",
        "capability": "finance",
    },
    {
        "id": "reduce_owner_dependency",
        "title": "Reduce owner dependency",
        "category": "COO capacity",
        "summary": "Find work that still requires the owner because next actions, tasks, or approvals are unassigned.",
        "prerequisites": ["Tasks and opportunities"],
        "permissions": ["read operations"],
        "outputs": ["Owner-dependency investigation"],
        "measurement": "Share of open work with a named owner and date",
        "capability": "operations",
    },
    {
        "id": "website_diagnosis",
        "title": "Diagnose the website and funnel",
        "category": "CMO acquisition",
        "summary": "Review public positioning only. Private analytics stay unavailable until authorized.",
        "prerequisites": ["Public website URL in the company profile or diagnostic"],
        "permissions": ["public web read"],
        "outputs": ["Public observations", "hypotheses", "missing private data"],
        "measurement": "Qualified applications or connected conversion after implementation",
        "capability": "marketing",
    },
    {
        "id": "executive_meeting",
        "title": "Prepare the executive meeting",
        "category": "Accountability",
        "summary": "Assemble the current finding, pending approvals, and review dates into a concise owner brief.",
        "prerequisites": ["At least one investigation"],
        "permissions": ["read company memory"],
        "outputs": ["Decision brief"],
        "measurement": "Decisions closed by the review date",
        "capability": "accountability",
    },
]


def list_playbooks() -> list[dict]:
    return PLAYBOOKS


def get_playbook(playbook_id: str) -> dict | None:
    return next((p for p in PLAYBOOKS if p["id"] == playbook_id), None)


def run_playbook(org_id: str, user_id: str, playbook_id: str) -> dict:
    book = get_playbook(playbook_id)
    if not book:
        return {"error": "Unknown playbook"}
    if playbook_id == "forecast_cash":
        facts = list_facts(org_id)
        result = {
            "playbook": book,
            "status": "blocked",
            "finding": "A numeric cash forecast requires accounting, bank, or payment data. Those connections are not authorized in this workspace.",
            "missing": ["quickbooks_or_xero", "bank_or_stripe_payouts"],
            "facts": facts,
        }
        row = q1(
            """
            insert into academy_runs (org_id, user_id, playbook_id, status, result)
            values (%s, %s, %s, 'blocked', %s) returning *
            """,
            (org_id, user_id, playbook_id, jsonb(result)),
        )
        return {"run": row, **result}

    investigation = run_investigation(
        org_id, user_id, prompt=book["title"], trigger="academy", capability=book["capability"]
    )
    result = {"playbook": book, "investigation": investigation, "status": "completed"}
    row = q1(
        """
        insert into academy_runs (org_id, user_id, playbook_id, status, investigation_id, result)
        values (%s, %s, %s, 'completed', %s, %s) returning *
        """,
        (org_id, user_id, playbook_id, investigation["id"], jsonb({"investigation_id": str(investigation["id"])})),
    )
    return {"run": row, **result}


def list_runs(org_id: str) -> list[dict]:
    return q(
        "select * from academy_runs where org_id = %s order by created_at desc limit 30",
        (org_id,),
    )
