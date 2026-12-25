"""Eight-case competing-explanations engine for an application drop.

The same observed decline (for example 420 to 330) can be caused by different
mechanisms. The engine scores each explanation from the evidence that is
actually present and refuses a root-cause claim when evidence is missing or
conflicting.
"""
from __future__ import annotations

from typing import Any

CASES = (
    "mobile_form_release",
    "tracking_only",
    "traffic_mix_shift",
    "sales_conversion",
    "ad_creative_fatigue",
    "lead_quality",
    "pricing_offer_friction",
    "insufficient_evidence",
)

STATEMENTS = {
    "mobile_form_release": "Mobile qualified applications declined after a form or release failure.",
    "tracking_only": "The application drop is a tracking or telemetry failure. Downstream collections stayed flat.",
    "traffic_mix_shift": "A shift in traffic mix explains the application decline.",
    "sales_conversion": "Sales conversion deteriorated and is the primary cause of the collection decline.",
    "ad_creative_fatigue": "Ad creative fatigue reduced qualified demand while spend stayed in market.",
    "lead_quality": "Lead quality dropped, so fewer applications converted even if volume looked similar upstream.",
    "pricing_offer_friction": "Pricing or offer friction reduced completed applications after interest was shown.",
    "insufficient_evidence": "The application decline is observed, but the available evidence cannot isolate a root cause.",
}


def _num(evidence: dict, key: str) -> float | None:
    value = evidence.get(key)
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _flag(evidence: dict, key: str) -> bool | None:
    if key not in evidence or evidence.get(key) is None:
        return None
    return bool(evidence.get(key))


def diagnose_application_drop(evidence: dict[str, Any] | None) -> dict[str, Any]:
    evidence = dict(evidence or {})
    before = _num(evidence, "applications_before")
    after = _num(evidence, "applications_after")
    drop = None
    if before and after is not None and before > 0:
        drop = (before - after) / before

    scores: dict[str, float] = {case: 0.0 for case in CASES}
    notes: dict[str, list[str]] = {case: [] for case in CASES}

    mobile_errors = _flag(evidence, "mobile_form_errors")
    release = _flag(evidence, "release_deployed")
    collections_flat = _flag(evidence, "collections_flat")
    crm_flat = _flag(evidence, "crm_applications_flat")
    ga4_drop = _flag(evidence, "ga4_drop")
    mix_shift = _flag(evidence, "traffic_mix_shift")
    conversion_drop = _flag(evidence, "sales_conversion_drop")
    ctr_drop = _flag(evidence, "ad_ctr_drop")
    quality_drop = _flag(evidence, "lead_quality_drop")
    pricing = _flag(evidence, "pricing_objections_up")
    spend_stable = _flag(evidence, "ad_spend_stable")

    known_flags = [
        mobile_errors, release, collections_flat, crm_flat, ga4_drop, mix_shift,
        conversion_drop, ctr_drop, quality_drop, pricing, spend_stable,
    ]
    known_count = sum(1 for flag in known_flags if flag is not None)

    if drop is None:
        scores["insufficient_evidence"] = 1.0
        notes["insufficient_evidence"].append("Application counts before and after the period are missing.")
    elif drop < 0.08:
        scores["insufficient_evidence"] = 0.8
        notes["insufficient_evidence"].append("The application change is too small to treat as a material drop.")
    else:
        notes["insufficient_evidence"].append(
            f"Applications moved from {before:.0f} to {after:.0f} ({drop:.0%} decline)."
        )

    if mobile_errors and (release is not False):
        scores["mobile_form_release"] += 0.7
        notes["mobile_form_release"].append("Mobile form errors were observed.")
        if release:
            scores["mobile_form_release"] += 0.2
            notes["mobile_form_release"].append("A funnel release landed in the same window.")
    if mobile_errors is False:
        scores["mobile_form_release"] -= 0.4

    if ga4_drop and crm_flat and collections_flat:
        scores["tracking_only"] += 0.9
        notes["tracking_only"].append("Analytics fell while CRM applications and collections stayed flat.")
    if collections_flat is False and ga4_drop:
        scores["tracking_only"] -= 0.5
        notes["tracking_only"].append("Collections also moved, so a tracking-only explanation is weaker.")
    if crm_flat is False and ga4_drop:
        scores["tracking_only"] -= 0.3

    if mix_shift:
        scores["traffic_mix_shift"] += 0.75
        notes["traffic_mix_shift"].append("Traffic mix shifted in the same window as the application drop.")
    if mix_shift is False:
        scores["traffic_mix_shift"] -= 0.3

    if conversion_drop and collections_flat is not True:
        scores["sales_conversion"] += 0.75
        notes["sales_conversion"].append("Sales conversion declined with the commercial result.")
    if conversion_drop is False:
        scores["sales_conversion"] -= 0.35

    if ctr_drop and spend_stable is not False:
        scores["ad_creative_fatigue"] += 0.7
        notes["ad_creative_fatigue"].append("Ad click-through declined while spend remained in market.")
    if ctr_drop is False:
        scores["ad_creative_fatigue"] -= 0.3

    if quality_drop:
        scores["lead_quality"] += 0.75
        notes["lead_quality"].append("Lead quality indicators deteriorated.")
    if quality_drop is False:
        scores["lead_quality"] -= 0.3

    if pricing:
        scores["pricing_offer_friction"] += 0.75
        notes["pricing_offer_friction"].append("Pricing or offer objections increased after interest was shown.")
    if pricing is False:
        scores["pricing_offer_friction"] -= 0.3

    ranked = sorted(
        ((case, scores[case]) for case in CASES if case != "insufficient_evidence"),
        key=lambda item: item[1],
        reverse=True,
    )
    top_case, top_score = ranked[0]
    second_score = ranked[1][1]
    conflict = top_score >= 0.6 and second_score >= 0.6 and abs(top_score - second_score) < 0.15
    thin = known_count < 2 or drop is None

    if thin or conflict or top_score < 0.55:
        winner = "insufficient_evidence"
        if conflict:
            notes["insufficient_evidence"].append("Competing explanations are both supported. No single root cause is claimed.")
        elif thin:
            notes["insufficient_evidence"].append("Too few independent signals are present to isolate a cause.")
        else:
            notes["insufficient_evidence"].append("No explanation cleared the evidence threshold.")
    else:
        winner = top_case

    hypotheses = []
    rank = 1
    for case in CASES:
        if case == winner:
            status = "supported"
        elif case == "insufficient_evidence" and winner != "insufficient_evidence":
            status = "rejected"
        elif scores[case] >= 0.55 and case != winner:
            status = "unknown"
        elif scores[case] <= 0:
            status = "rejected" if known_count else "unknown"
        else:
            status = "unknown"
        if case == winner:
            status = "supported"
        hypotheses.append({
            "case": case,
            "statement": STATEMENTS[case],
            "status": status,
            "rank": rank,
            "score": round(scores[case], 3),
            "evidence": [{"note": note} for note in notes[case]] or [{"note": "No direct signal for this explanation."}],
        })
        rank += 1

    impact = 0.0
    if before and after is not None and drop and drop > 0:
        impact = max(before - after, 0) * float(evidence.get("value_per_application") or 450)

    return {
        "binding_constraint": winner,
        "finding": _finding(winner, before, after, drop),
        "hypotheses": hypotheses,
        "impact_low": round(impact * 0.6, 2),
        "impact_high": round(impact * 1.1, 2),
        "confidence": 0.38 if winner == "insufficient_evidence" else 0.74,
        "applications_before": before,
        "applications_after": after,
    }


def _finding(winner: str, before: float | None, after: float | None, drop: float | None) -> str:
    observed = ""
    if before is not None and after is not None:
        observed = f"Qualified applications moved from {before:.0f} to {after:.0f}. "
    if winner == "insufficient_evidence":
        return observed + "The decline is recorded, but the current evidence cannot isolate a root cause."
    return observed + STATEMENTS[winner]


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def evidence_from_records(records: list[dict], metrics: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a diagnosis evidence bag from normalized source records."""
    metrics = metrics or {}
    evidence: dict[str, Any] = {}
    apps = []
    collections = []
    spend = []
    ctrs = []
    conversions = []
    quality = []
    objections = []
    mobile_errors = []
    releases = []
    mix = []
    crm_apps = []
    ga4_apps = []
    for row in records:
        payload = row.get("payload") or {}
        kind = (row.get("record_type") or "").lower()
        if kind in {"application", "applications", "funnel"}:
            if payload.get("applications") is not None:
                apps.append(float(payload["applications"]))
            if payload.get("period") == "before" and payload.get("applications") is not None:
                evidence["applications_before"] = float(payload["applications"])
            if payload.get("period") == "after" and payload.get("applications") is not None:
                evidence["applications_after"] = float(payload["applications"])
        if kind in {"charge", "payment", "collection"}:
            collections.append(float(payload.get("amount") or 0))
        if kind in {"ad_spend", "ads", "campaign"}:
            spend.append(float(payload.get("spend") or payload.get("amount") or 0))
            if payload.get("ctr") is not None:
                ctrs.append(float(payload["ctr"]))
        if payload.get("sales_conversion") is not None:
            conversions.append(float(payload["sales_conversion"]))
        if payload.get("lead_quality") is not None:
            quality.append(float(payload["lead_quality"]))
        if payload.get("pricing_objections") is not None:
            objections.append(float(payload["pricing_objections"]))
        if payload.get("mobile_form_errors") is not None:
            mobile_errors.append(_as_bool(payload["mobile_form_errors"]))
        if payload.get("release_deployed") is not None:
            releases.append(_as_bool(payload["release_deployed"]))
        if payload.get("traffic_mix_shift") is not None:
            mix.append(_as_bool(payload["traffic_mix_shift"]))
        if payload.get("crm_applications") is not None:
            crm_apps.append(float(payload["crm_applications"]))
        if payload.get("ga4_applications") is not None:
            ga4_apps.append(float(payload["ga4_applications"]))
        if payload.get("collections_flat") is not None:
            evidence["collections_flat"] = _as_bool(payload["collections_flat"])
        if payload.get("crm_applications_flat") is not None:
            evidence["crm_applications_flat"] = _as_bool(payload["crm_applications_flat"])
        if payload.get("ga4_drop") is not None:
            evidence["ga4_drop"] = _as_bool(payload["ga4_drop"])
        if payload.get("ad_spend_stable") is not None:
            evidence["ad_spend_stable"] = _as_bool(payload["ad_spend_stable"])
        if payload.get("sales_conversion_drop") is not None:
            evidence["sales_conversion_drop"] = _as_bool(payload["sales_conversion_drop"])
        if payload.get("ad_ctr_drop") is not None:
            evidence["ad_ctr_drop"] = _as_bool(payload["ad_ctr_drop"])
        if payload.get("lead_quality_drop") is not None:
            evidence["lead_quality_drop"] = _as_bool(payload["lead_quality_drop"])
        if payload.get("pricing_objections_up") is not None:
            evidence["pricing_objections_up"] = _as_bool(payload["pricing_objections_up"])

    if "applications_before" not in evidence and len(apps) >= 2:
        evidence["applications_before"] = apps[0]
        evidence["applications_after"] = apps[-1]
    if mobile_errors:
        evidence["mobile_form_errors"] = any(mobile_errors)
    if releases:
        evidence["release_deployed"] = any(releases)
    if mix:
        evidence["traffic_mix_shift"] = any(mix)
    if conversions and len(conversions) >= 2:
        evidence["sales_conversion_drop"] = conversions[-1] < conversions[0] * 0.9
    if ctrs and len(ctrs) >= 2:
        evidence["ad_ctr_drop"] = ctrs[-1] < ctrs[0] * 0.85
    if quality and len(quality) >= 2:
        evidence["lead_quality_drop"] = quality[-1] < quality[0] * 0.9
    if objections and len(objections) >= 2:
        evidence["pricing_objections_up"] = objections[-1] > objections[0] * 1.15
    if collections and "collections_flat" not in evidence and len(collections) >= 2:
        evidence["collections_flat"] = abs(collections[-1] - collections[0]) / max(collections[0], 1) < 0.05
    if spend and "ad_spend_stable" not in evidence and len(spend) >= 2:
        evidence["ad_spend_stable"] = abs(spend[-1] - spend[0]) / max(spend[0], 1) < 0.08
    if metrics.get("collections") is not None and "collections_flat" not in evidence:
        evidence.setdefault("collections", metrics.get("collections"))
    return evidence


def evidence_from_live_records(records: list[dict], metrics: dict | None = None, snapshot: dict | None = None) -> dict:
    """Derive competing-explanation flags from live synced metrics, not only CSV labels."""
    evidence = evidence_from_records(records, metrics)
    snapshot = snapshot or {}
    dated_apps: list[tuple[str, float]] = []
    dated_sessions: list[tuple[str, float]] = []
    dated_spend: list[tuple[str, float]] = []
    dated_ctr: list[tuple[str, float]] = []
    dated_collections: list[tuple[str, float]] = []
    mobile_errors = False
    for row in records:
        payload = row.get("payload") or {}
        kind = (row.get("record_type") or "").lower()
        date = str(payload.get("date") or payload.get("created") or "")[:10]
        if kind in {"analytics", "funnel", "application"}:
            apps = payload.get("conversions") or payload.get("applications") or payload.get("ga4_applications")
            if apps is not None:
                dated_apps.append((date, float(apps)))
            if payload.get("sessions") is not None:
                dated_sessions.append((date, float(payload["sessions"])))
            if str(payload.get("device") or "").lower() == "mobile" and payload.get("dropoff") and float(payload.get("dropoff") or 0) > 0.6:
                mobile_errors = True
        if kind in {"insight", "campaign"}:
            if payload.get("spend") is not None:
                dated_spend.append((date, float(payload.get("spend") or 0)))
            if payload.get("ctr") is not None:
                dated_ctr.append((date, float(payload.get("ctr") or 0)))
        if kind in {"charge", "payment", "invoice"} and str(payload.get("status") or "").lower() in {"succeeded", "paid", ""}:
            dated_collections.append((date, float(payload.get("amount") or 0)))
        if payload.get("mobile_form_errors"):
            mobile_errors = True
    if "applications_before" not in evidence and len(dated_apps) >= 2:
        ordered = sorted(dated_apps, key=lambda item: item[0])
        mid = max(len(ordered) // 2, 1)
        evidence["applications_before"] = sum(v for _, v in ordered[:mid])
        evidence["applications_after"] = sum(v for _, v in ordered[mid:])
    if dated_spend and "ad_spend_stable" not in evidence:
        ordered = sorted(dated_spend, key=lambda item: item[0])
        mid = max(len(ordered) // 2, 1)
        before = sum(v for _, v in ordered[:mid]) or 1
        after = sum(v for _, v in ordered[mid:])
        evidence["ad_spend_stable"] = abs(after - before) / before < 0.08
        evidence["ad_spend"] = before + after
    if dated_ctr and "ad_ctr_drop" not in evidence and len(dated_ctr) >= 2:
        ordered = sorted(dated_ctr, key=lambda item: item[0])
        evidence["ad_ctr_drop"] = ordered[-1][1] < ordered[0][1] * 0.85
    if dated_collections and "collections_flat" not in evidence:
        ordered = sorted(dated_collections, key=lambda item: item[0])
        mid = max(len(ordered) // 2, 1)
        before = sum(v for _, v in ordered[:mid]) or 1
        after = sum(v for _, v in ordered[mid:])
        evidence["collections_flat"] = abs(after - before) / before < 0.05
        evidence["collections_before"] = before
        evidence["collections_after"] = after
    if mobile_errors:
        evidence["mobile_form_errors"] = True
    finance = (snapshot.get("finance") or {})
    acquisition = (snapshot.get("acquisition") or {})
    revenue = (snapshot.get("revenue") or {})
    if finance.get("net_collections") is not None:
        evidence.setdefault("collections", finance.get("net_collections"))
    if acquisition.get("ad_spend"):
        evidence.setdefault("ad_spend", acquisition.get("ad_spend"))
    if revenue.get("win_rate") is not None and "sales_conversion_drop" not in evidence:
        evidence["sales_conversion_drop"] = float(revenue["win_rate"]) < 0.2
    if dated_sessions and dated_apps:
        evidence.setdefault("ga4_drop", True if evidence.get("applications_after") is not None and evidence.get("applications_before") and evidence["applications_after"] < evidence["applications_before"] * 0.85 else evidence.get("ga4_drop"))
    return evidence


def diagnose_from_live_metrics(evidence: dict, snapshot: dict | None = None) -> dict:
    snapshot = snapshot or {}
    diagnosis = diagnose_application_drop(evidence)
    collections = float((snapshot.get("finance") or {}).get("net_collections") or evidence.get("collections") or 0)
    failed = float((snapshot.get("finance") or {}).get("failed_payments") or 0)
    ar_total = float((snapshot.get("finance") or {}).get("ar_total") or 0)
    stalled = float((snapshot.get("revenue") or {}).get("stalled_value") or 0)
    spend = float((snapshot.get("acquisition") or {}).get("ad_spend") or evidence.get("ad_spend") or 0)
    hypotheses = list(diagnosis.get("hypotheses") or [])
    hypotheses.append({
        "statement": "Failed payments or aged receivables are suppressing cash.",
        "status": "supported" if failed or ar_total else "unknown" if not (snapshot.get("finance") or {}).get("has_records") else "rejected",
        "rank": 9,
        "evidence": [{"failed_payments": failed, "ar_total": ar_total, "impact_low": failed, "impact_high": failed + ar_total}],
        "impact_low": failed,
        "impact_high": failed + ar_total,
    })
    hypotheses.append({
        "statement": "Stalled pipeline follow-up is the binding revenue constraint.",
        "status": "supported" if stalled else "unknown",
        "rank": 10,
        "evidence": [{"stalled_value": stalled, "impact_low": stalled * 0.1, "impact_high": stalled * 0.25}],
        "impact_low": round(stalled * 0.1, 2),
        "impact_high": round(stalled * 0.25, 2),
    })
    if diagnosis.get("binding_constraint") == "insufficient_evidence" and (failed or ar_total or stalled):
        if failed + ar_total >= stalled * 0.25:
            diagnosis["binding_constraint"] = "cash_ar_margin"
            diagnosis["finding"] = (
                f"Live finance records show ${failed:,.0f} failed payments and ${ar_total:,.0f} open receivables. "
                "This cash constraint currently outranks an unisolated funnel explanation."
            )
            diagnosis["impact_low"] = failed
            diagnosis["impact_high"] = failed + ar_total
        elif stalled:
            diagnosis["binding_constraint"] = "pipeline_follow_up"
            diagnosis["finding"] = f"Live CRM records show ${stalled:,.0f} of stalled pipeline value."
            diagnosis["impact_low"] = round(stalled * 0.1, 2)
            diagnosis["impact_high"] = round(stalled * 0.25, 2)
    diagnosis["hypotheses"] = hypotheses
    diagnosis["live"] = True
    diagnosis["collections"] = collections
    diagnosis["ad_spend"] = spend
    return diagnosis
