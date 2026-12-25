"""Org-scoped read tools for executive chat. Writes stay approval-gated elsewhere."""
from __future__ import annotations

from typing import Any

from ..db import q
from .brain import analyze as brain_analyze
from .finance_engine import pipeline_analysis, run_finance_metrics
from .knowledge import search
from .memory import list_facts, search_facts
from .python_sandbox import SandboxError, run_analysis

READ_TOOL_NAMES = {
    "query_source_records",
    "run_finance_metrics",
    "run_pipeline_analysis",
    "get_company_memory",
    "search_knowledge",
    "run_python_analysis",
    "run_brain_analysis",
}

READ_TOOLS = [
    {
        "name": "query_source_records",
        "description": "Read org-scoped source_records with optional provider, record_type, and aggregation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "provider": {"type": "string"},
                "record_type": {"type": "string"},
                "limit": {"type": "integer"},
                "aggregate": {"type": "string", "description": "count, sum_amount, or none"},
            },
        },
    },
    {
        "name": "run_finance_metrics",
        "description": "Compute exact collections, refunds, failed payments, AR aging, MRR, and the 13-week cash forecast from source_records.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "run_pipeline_analysis",
        "description": "Compute stalled deals, stage conversion, and follow-up gaps from CRM or workspace deals.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_company_memory",
        "description": "Return persistent company facts and connection flags for this workspace.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "search_knowledge",
        "description": "Search the workspace knowledge layer.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}},
            "required": ["query"],
        },
    },
    {
        "name": "run_python_analysis",
        "description": "Run isolated Python math over this org's source_records. No network, filesystem, or imports outside the allowlist.",
        "input_schema": {
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
        },
    },
    {
        "name": "run_brain_analysis",
        "description": "Cross-check Finance, Revenue, Acquisition, and Operations and return the highest-dollar binding constraint.",
        "input_schema": {"type": "object", "properties": {}},
    },
]


def query_source_records(org_id: str, arguments: dict | None = None) -> dict:
    arguments = arguments or {}
    limit = min(int(arguments.get("limit") or 50), 200)
    clauses = ["org_id = %s"]
    params: list[Any] = [org_id]
    if arguments.get("provider"):
        clauses.append("provider = %s")
        params.append(arguments["provider"])
    if arguments.get("record_type"):
        clauses.append("record_type = %s")
        params.append(arguments["record_type"])
    where = " and ".join(clauses)
    rows = q(
        f"""
        select provider, record_type, external_id, payload, observed_at
        from source_records where {where}
        order by observed_at desc limit %s
        """,
        tuple(params + [limit]),
    )
    aggregate = (arguments.get("aggregate") or "none").lower()
    summary: dict[str, Any] = {"count": len(rows)}
    if aggregate == "sum_amount":
        summary["sum_amount"] = round(sum(float((r.get("payload") or {}).get("amount") or 0) for r in rows), 2)
    return {"records": rows, "summary": summary, "org_scoped": True}


def execute_read_tool(org_id: str, name: str, arguments: dict | None = None) -> dict:
    arguments = arguments or {}
    if name == "query_source_records":
        return query_source_records(org_id, arguments)
    if name == "run_finance_metrics":
        return run_finance_metrics(org_id)
    if name == "run_pipeline_analysis":
        return pipeline_analysis(org_id)
    if name == "get_company_memory":
        query = str(arguments.get("query") or "")
        return {"facts": search_facts(org_id, query) if query else list_facts(org_id)}
    if name == "search_knowledge":
        return {"items": search(org_id, str(arguments.get("query") or ""), int(arguments.get("limit") or 8))}
    if name == "run_python_analysis":
        records = q(
            "select provider, record_type, payload from source_records where org_id = %s",
            (org_id,),
        )
        try:
            return run_analysis(str(arguments.get("code") or "result = {'n': len(records)}"), records=records)
        except SandboxError as exc:
            return {"ok": False, "error": str(exc)}
    if name == "run_brain_analysis":
        return brain_analyze(org_id)
    raise ValueError(f"Unknown read tool: {name}")
