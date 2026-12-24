"""Read-only analytical SDK over normalized workspace data.

Write tools stay behind approval. Every analytical call is audit-logged.
"""
from __future__ import annotations

from typing import Any, Callable

from ..db import jsonb, q, q1
from .audit import record
from .memory import list_facts
from .metrics import metric_map, source_record_count

READ_TOOLS = {
    "list_metrics",
    "list_source_records",
    "company_memory",
    "collections_vs_ad_spend",
    "stage_conversion",
    "cac_payback",
    "margin_leakage",
}


def _log(org_id: str, user_id: str | None, tool: str, arguments: dict, result: dict) -> None:
    q1(
        """
        insert into tool_call_audit (org_id, user_id, tool_name, arguments, result)
        values (%s, %s, %s, %s, %s) returning id
        """,
        (org_id, user_id, tool, jsonb(arguments), jsonb(result)),
    )
    record(org_id, user_id, "tool.analytical", {"tool": tool})


def list_metrics(org_id: str) -> dict:
    return {"metrics": metric_map(org_id), "source_records": source_record_count(org_id)}


def list_source_records(org_id: str, record_type: str | None = None, limit: int = 50) -> dict:
    if record_type:
        rows = q(
            """
            select id, provider, record_type, external_id, payload, provenance, observed_at
            from source_records where org_id = %s and record_type = %s
            order by observed_at desc limit %s
            """,
            (org_id, record_type, limit),
        )
    else:
        rows = q(
            """
            select id, provider, record_type, external_id, payload, provenance, observed_at
            from source_records where org_id = %s
            order by observed_at desc limit %s
            """,
            (org_id, limit),
        )
    return {"records": rows, "count": len(rows)}


def company_memory(org_id: str) -> dict:
    profile = q1("select * from company_profiles where org_id = %s", (org_id,))
    return {"profile": profile, "facts": list_facts(org_id)}


def collections_vs_ad_spend(org_id: str) -> dict:
    metrics = metric_map(org_id)
    collections = float(metrics.get("collections") or 0)
    spend = float(metrics.get("ad_spend") or 0)
    ratio = (collections / spend) if spend else None
    return {
        "collections": collections,
        "ad_spend": spend,
        "collections_per_ad_dollar": ratio,
        "labeled_sample": source_record_count(org_id) == 0,
    }


def stage_conversion(org_id: str) -> dict:
    metrics = metric_map(org_id)
    return {
        "lead_count": metrics.get("lead_count"),
        "won_count": metrics.get("won_count"),
        "stage_conversion": metrics.get("stage_conversion"),
        "labeled_sample": source_record_count(org_id) == 0,
    }


def cac_payback(org_id: str) -> dict:
    metrics = metric_map(org_id)
    cac = metrics.get("cac_proxy")
    collections = metrics.get("collections")
    won = metrics.get("won_count") or 0
    payback = None
    if cac and collections and won:
        monthly = collections / max(won, 1)
        payback = cac / monthly if monthly else None
    return {"cac_proxy": cac, "payback_periods": payback, "labeled_sample": source_record_count(org_id) == 0}


def margin_leakage(org_id: str) -> dict:
    metrics = metric_map(org_id)
    revenue = metrics.get("revenue")
    margin = metrics.get("gross_margin")
    leakage = None
    if revenue is not None and margin is not None:
        leakage = revenue * max(0.0, 0.4 - float(margin))
    return {
        "revenue": revenue,
        "gross_margin": margin,
        "estimated_leakage": leakage,
        "labeled_sample": source_record_count(org_id) == 0,
    }


REGISTRY: dict[str, Callable[..., dict]] = {
    "list_metrics": list_metrics,
    "list_source_records": list_source_records,
    "company_memory": company_memory,
    "collections_vs_ad_spend": collections_vs_ad_spend,
    "stage_conversion": stage_conversion,
    "cac_payback": cac_payback,
    "margin_leakage": margin_leakage,
}


def call_tool(org_id: str, user_id: str | None, name: str, arguments: dict | None = None) -> dict[str, Any]:
    arguments = arguments or {}
    if name not in READ_TOOLS:
        raise ValueError("Only read-only analytical tools are available in this SDK.")
    fn = REGISTRY[name]
    if name == "list_source_records":
        result = fn(org_id, arguments.get("record_type"), int(arguments.get("limit") or 50))
    else:
        result = fn(org_id)
    _log(org_id, user_id, name, arguments, {"ok": True, "keys": list(result.keys())})
    return result


def list_tools() -> list[dict]:
    return [{"name": name, "mode": "read"} for name in sorted(READ_TOOLS)]
