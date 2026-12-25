"""Persistent company memory. Every material fact stores source, time, and confidence."""
from __future__ import annotations

from typing import Any

from ..db import q, q1, jsonb, execute
from .embeddings import cosine, embed_text


def upsert_fact(
    org_id: str,
    fact_key: str,
    fact_value: Any,
    source: str,
    confidence: float,
    permission_scope: str = "org",
) -> dict:
    row = q1(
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
    try:
        vec, _model = embed_text(f"{fact_key} {fact_value}")
        execute("update company_facts set embedding = %s where org_id = %s and fact_key = %s", (jsonb(vec), org_id, fact_key))
    except Exception:
        pass
    return row


def list_facts(org_id: str) -> list[dict]:
    return q(
        "select * from company_facts where org_id = %s order by fact_key",
        (org_id,),
    )


def search_facts(org_id: str, query: str, limit: int = 8) -> list[dict]:
    facts = list_facts(org_id)
    if not query.strip():
        return facts[:limit]
    query_vec, _ = embed_text(query)
    scored = []
    for fact in facts:
        vec = fact.get("embedding")
        if isinstance(vec, str):
            try:
                import json
                vec = json.loads(vec)
            except Exception:
                vec = None
        if not isinstance(vec, list):
            vec, _ = embed_text(f"{fact.get('fact_key')} {fact.get('fact_value')}")
        lexical = 1.0 if query.lower() in str(fact.get("fact_key") or "").lower() or query.lower() in str(fact.get("fact_value") or "").lower() else 0.0
        scored.append({**fact, "hybrid": 0.6 * cosine(query_vec, vec) + 0.4 * lexical})
    scored.sort(key=lambda item: item["hybrid"], reverse=True)
    return scored[:limit]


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
    connections = q(
        """
        select c.provider, c.status, c.category, c.synced_record_count,
               (select count(*) from source_records s where s.org_id = c.org_id and s.provider = c.provider) as record_count
        from connections c
        where c.org_id = %s
        """,
        (org_id,),
    )
    finance_providers = {"stripe", "quickbooks", "xero", "whop"}
    crm_providers = {"hubspot", "gohighlevel", "close", "salesforce"}
    ads_providers = {"meta_ads", "google_ads"}
    comms_providers = {"gmail", "outlook", "slack", "twilio"}

    def _flag(providers: set[str]) -> dict:
        connected = [
            row for row in connections
            if row["provider"] in providers and row["status"] == "connected"
        ]
        records = sum(int(row.get("record_count") or 0) for row in connections if row["provider"] in providers)
        return {
            "value": bool(connected),
            "providers": [row["provider"] for row in connected],
            "record_count": records,
            "note": (
                f"Connected: {', '.join(row['provider'] for row in connected)}. Synced records: {records}."
                if connected else
                "No authorized connection in this category."
            ),
        }

    finance = _flag(finance_providers)
    crm = _flag(crm_providers)
    ads = _flag(ads_providers)
    comms = _flag(comms_providers)
    upsert_fact(org_id, "finance_connected", finance, "dealflow.connections", 1.0)
    upsert_fact(org_id, "crm_connected", crm, "dealflow.connections", 1.0)
    upsert_fact(org_id, "ads_connected", ads, "dealflow.connections", 1.0)
    upsert_fact(org_id, "comms_connected", comms, "dealflow.connections", 1.0)
    return list_facts(org_id)
