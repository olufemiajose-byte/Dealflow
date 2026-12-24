"""Persistent company memory. Every material fact stores source, time, and confidence."""
from __future__ import annotations

from typing import Any

from ..db import q, q1, jsonb


def upsert_fact(
    org_id: str,
    fact_key: str,
    fact_value: Any,
    source: str,
    confidence: float,
    permission_scope: str = "org",
) -> dict:
    return q1(
        """
        insert into company_facts (org_id, fact_key, fact_value, source, confidence, permission_scope, observed_at)
        values (%s, %s, %s, %s, %s, %s, now())
        on conflict (org_id, fact_key) do update set
          fact_value = excluded.fact_value,
          source = excluded.source,
          confidence = excluded.confidence,
          permission_scope = excluded.permission_scope,
          observed_at = now()
        returning *
        """,
        (org_id, fact_key, jsonb(fact_value), source, confidence, permission_scope),
    )


def list_facts(org_id: str) -> list[dict]:
    return q(
        "select * from company_facts where org_id = %s order by fact_key",
        (org_id,),
    )


def refresh_from_operating_data(org_id: str) -> list[dict]:
    """Rebuild memory from live DealFlow records. Never invents missing finance data."""
    pipeline = q1(
        """
        select count(*) as n,
               coalesce(sum(value), 0) as value,
               count(*) filter (
                 where next_action is null or next_action_due is null or next_action_due < current_date
               ) as stalled
        from deals
        where org_id = %s and status = 'active'
          and stage not in ('closed_won', 'closed_lost', 'filtered_out')
        """,
        (org_id,),
    ) or {"n": 0, "value": 0, "stalled": 0}
    contacts = q1("select count(*) as n from contacts where org_id = %s", (org_id,)) or {"n": 0}
    tasks = q1(
        "select count(*) as n from tasks where org_id = %s and not done and due_date <= current_date",
        (org_id,),
    ) or {"n": 0}
    profile = q1(
        "select role_key, goals, bottleneck, markets from profiles where org_id = %s limit 1",
        (org_id,),
    ) or {}

    upsert_fact(org_id, "active_deal_count", {"value": int(pipeline["n"])}, "dealflow.pipeline", 0.95)
    upsert_fact(org_id, "active_pipeline_value", {"value": float(pipeline["value"] or 0)}, "dealflow.pipeline", 0.9)
    upsert_fact(org_id, "stalled_deal_count", {"value": int(pipeline["stalled"])}, "dealflow.heartbeat", 0.95)
    upsert_fact(org_id, "contact_count", {"value": int(contacts["n"])}, "dealflow.crm", 0.95)
    upsert_fact(org_id, "tasks_due", {"value": int(tasks["n"])}, "dealflow.tasks", 0.95)
    if profile.get("role_key"):
        upsert_fact(org_id, "operating_role", {"value": profile["role_key"]}, "dealflow.profile", 0.8)
    if profile.get("goals"):
        upsert_fact(org_id, "owner_goals", profile["goals"], "dealflow.profile", 0.7)
    if profile.get("bottleneck"):
        upsert_fact(org_id, "stated_bottleneck", {"value": profile["bottleneck"]}, "dealflow.profile", 0.6)
    upsert_fact(
        org_id,
        "finance_connected",
        {"value": False, "note": "Accounting and bank data are not connected in this workspace."},
        "dealflow.connections",
        1.0,
    )
    return list_facts(org_id)
