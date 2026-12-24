"""Deterministic metrics from source records. Missing sources stay unlabeled as live."""
from __future__ import annotations

from ..db import execute, jsonb, q, q1


def recompute_metrics(org_id: str) -> list[dict]:
    records = q("select provider, record_type, payload from source_records where org_id = %s", (org_id,))
    collections = 0.0
    ad_spend = 0.0
    leads = 0
    won = 0
    revenue = 0.0
    cogs = 0.0
    for row in records:
        payload = row.get("payload") or {}
        kind = (row.get("record_type") or "").lower()
        status = str(payload.get("status") or "").lower()
        if kind in {"charge", "payment", "collection"} and status in {"", "succeeded", "paid", "complete", "completed"}:
            if payload.get("paid") is not False and payload.get("refunded") is not True:
                collections += float(payload.get("amount") or payload.get("collected") or 0)
        elif kind == "invoice" and status in {"paid", "succeeded"}:
            collections += float(payload.get("amount") or payload.get("collected") or 0)
        if kind in {"ad_spend", "ads", "campaign"}:
            ad_spend += float(payload.get("spend") or payload.get("amount") or 0)
        if kind in {"lead", "contact", "opportunity"}:
            leads += 1
            stage = str(payload.get("stage") or payload.get("status") or "").lower()
            if stage in {"won", "closed_won", "customer", "paid"}:
                won += 1
        if kind in {"pnl", "finance"}:
            revenue += float(payload.get("revenue") or 0)
            cogs += float(payload.get("cogs") or payload.get("cost") or 0)
    conversion = (won / leads) if leads else None
    margin = ((revenue - cogs) / revenue) if revenue else None
    values = {
        "collections": collections,
        "ad_spend": ad_spend,
        "lead_count": float(leads),
        "won_count": float(won),
        "stage_conversion": conversion,
        "revenue": revenue,
        "gross_margin": margin,
        "cac_proxy": (ad_spend / won) if won else None,
    }
    execute("delete from metrics where org_id = %s and source = 'source_records'", (org_id,))
    out = []
    for key, value in values.items():
        if value is None:
            continue
        execute(
            """
            insert into metrics (org_id, metric_key, metric_value, unit, source, provenance)
            values (%s, %s, %s, %s, 'source_records', %s)
            """,
            (org_id, key, value, "usd" if key in {"collections", "ad_spend", "revenue", "cac_proxy"} else "ratio",
             jsonb({"record_count": len(records)})),
        )
        out.append({"metric_key": key, "metric_value": value})
    return out


def metric_map(org_id: str) -> dict:
    rows = q("select metric_key, metric_value from metrics where org_id = %s", (org_id,))
    return {r["metric_key"]: float(r["metric_value"]) if r["metric_value"] is not None else None for r in rows}


def source_record_count(org_id: str) -> int:
    row = q1("select count(*) as n from source_records where org_id = %s", (org_id,))
    return int(row["n"] if row else 0)
