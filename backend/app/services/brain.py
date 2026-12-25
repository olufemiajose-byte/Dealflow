"""Multi-department executive reasoning over live source_records.

Numbers are computed in code. The single highest-dollar binding constraint is
selected only after Finance, Revenue, Acquisition, and Operations are cross-checked.
"""
from __future__ import annotations

from typing import Any

from ..db import q
from .finance_engine import collections_snapshot, email_latency, pipeline_analysis
from .funnel_diagnosis import diagnose_from_live_metrics, evidence_from_live_records
from .metrics import metric_map, source_record_count
from .untrusted import wrap_untrusted


def _num(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _records(org_id: str) -> list[dict]:
    return q(
        "select provider, record_type, external_id, payload, observed_at from source_records where org_id = %s",
        (org_id,),
    )


def department_snapshot(org_id: str, records: list[dict] | None = None) -> dict:
    records = records if records is not None else _records(org_id)
    finance = collections_snapshot(org_id, records)
    pipeline = pipeline_analysis(org_id, records)
    email = email_latency(org_id, records)
    spend = 0.0
    impressions = 0.0
    clicks = 0.0
    conversions = 0.0
    sessions = 0.0
    mobile_sessions = 0.0
    meetings = 0.0
    show_rate = None
    cancellations = 0
    for row in records:
        payload = row.get("payload") or {}
        kind = (row.get("record_type") or "").lower()
        if kind in {"insight", "campaign", "ad_spend"}:
            spend += _num(payload.get("spend") or payload.get("amount"))
            impressions += _num(payload.get("impressions"))
            clicks += _num(payload.get("clicks"))
            conversions += _num(payload.get("conversions"))
        if kind in {"analytics", "funnel"}:
            sessions += _num(payload.get("sessions"))
            conversions += _num(payload.get("conversions") or payload.get("applications"))
            if str(payload.get("device") or "").lower() == "mobile":
                mobile_sessions += _num(payload.get("sessions"))
        if kind in {"meeting", "scheduled_event", "calendar_event"}:
            meetings += 1
        if kind == "meeting_metrics":
            show_rate = payload.get("show_rate")
            meetings = max(meetings, _num(payload.get("held")))
        if kind in {"cancellation", "churn_metrics"}:
            cancellations += int(_num(payload.get("cancelled_memberships") or 1))
    cac = (spend / conversions) if conversions else None
    return {
        "finance": {
            "net_collections": finance.get("net_collections"),
            "failed_payments": finance.get("failed_payments"),
            "ar_total": finance.get("ar_total"),
            "ar_aging": finance.get("ar_aging"),
            "mrr": finance.get("mrr"),
            "has_records": finance.get("has_finance_records"),
        },
        "revenue": {
            "stalled_value": pipeline.get("stalled_value"),
            "stalled_count": pipeline.get("stalled_count"),
            "win_rate": pipeline.get("win_rate"),
            "open_count": pipeline.get("open_count"),
        },
        "acquisition": {
            "ad_spend": round(spend, 2),
            "impressions": impressions,
            "clicks": clicks,
            "conversions": conversions,
            "sessions": sessions,
            "mobile_sessions": mobile_sessions,
            "cac": round(cac, 2) if cac is not None else None,
        },
        "operations": {
            "unanswered_threads": email.get("unanswered_threads"),
            "avg_response_hours": email.get("avg_response_hours"),
            "meetings": meetings,
            "show_rate": show_rate,
            "cancellations": cancellations,
        },
    }


def analyze(org_id: str) -> dict:
    records = _records(org_id)
    snap = department_snapshot(org_id, records)
    evidence = evidence_from_live_records(records, metric_map(org_id), snap)
    diagnosis = diagnose_from_live_metrics(evidence, snap)
    candidates = []

    finance_impact = _num(snap["finance"].get("failed_payments")) + _num(snap["finance"].get("ar_total"))
    if finance_impact > 0:
        candidates.append({
            "department": "finance",
            "constraint": "cash_ar_margin",
            "impact": finance_impact,
            "reason": "Failed payments and open receivables are suppressing collected cash.",
        })
    stalled = _num(snap["revenue"].get("stalled_value"))
    if stalled > 0:
        candidates.append({
            "department": "revenue",
            "constraint": "pipeline_follow_up",
            "impact": stalled * 0.25,
            "reason": "Stalled pipeline value is not converting to collections.",
        })
    spend = _num(snap["acquisition"].get("ad_spend"))
    collections = _num(snap["finance"].get("net_collections"))
    if spend > 0 and collections and spend > collections * 0.4:
        candidates.append({
            "department": "acquisition",
            "constraint": "cac_funnel",
            "impact": spend,
            "reason": "Acquisition spend is high relative to collected cash.",
        })
    unanswered = _num(snap["operations"].get("unanswered_threads"))
    if unanswered:
        candidates.append({
            "department": "operations",
            "constraint": "response_speed",
            "impact": unanswered * 450,
            "reason": "Unanswered conversations are delaying conversion.",
        })
    if diagnosis.get("impact_high"):
        candidates.append({
            "department": "acquisition",
            "constraint": diagnosis.get("binding_constraint"),
            "impact": _num(diagnosis.get("impact_high")),
            "reason": diagnosis.get("finding"),
        })
    winner = max(candidates, key=lambda c: c["impact"]) if candidates else {
        "department": "strategy",
        "constraint": "insufficient_operating_data" if not source_record_count(org_id) else "monitor_conversion",
        "impact": 0,
        "reason": "No material cross-system constraint is quantified from current records.",
    }
    return {
        "snapshot": snap,
        "evidence": evidence,
        "diagnosis": diagnosis,
        "binding": winner,
        "candidates": sorted(candidates, key=lambda c: c["impact"], reverse=True),
        "record_count": len(records),
        "untrusted_preview": wrap_untrusted("source_records", str(records[:3])[:1500]),
    }
