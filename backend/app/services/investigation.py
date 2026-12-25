"""Investigation lifecycle: hypotheses, quantified impact, prepared intervention.

Numbers come from the organization's own records. Missing finance or ads data
is labeled missing. Sample workspaces are labeled sample.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from ..db import q, q1, execute, jsonb
from .audit import record
from .connectors import workspace_data_mode
from .finance_engine import cash_forecast_13w, collections_snapshot, email_latency, pipeline_analysis
from .funnel_diagnosis import diagnose_application_drop, evidence_from_records
from .llm import complete_chat, provider_status
from .memory import list_facts, refresh_from_operating_data
from .metrics import metric_map, recompute_metrics, source_record_count
from .routing import route_capability


def _money(n: float | int | None) -> str:
    return f"${float(n or 0):,.0f}"


def _active_deals(org_id: str) -> list[dict]:
    return q(
        """
        select d.id, d.title, d.stage, d.score, d.probability, d.value, d.next_action,
               d.next_action_due, d.owner_user_id, d.updated_at, u.full_name as owner
        from deals d left join users u on u.id = d.owner_user_id
        where d.org_id = %s and d.status = 'active'
          and d.stage not in ('closed_won', 'closed_lost', 'filtered_out')
        order by d.value desc nulls last
        """,
        (org_id,),
    )


def _stalled(deals: list[dict]) -> list[dict]:
    today = date.today()
    out = []
    for d in deals:
        due = d.get("next_action_due")
        missing = not d.get("next_action") or not due
        overdue = bool(due and due < today)
        if missing or overdue:
            out.append(d)
    return out


def _idle(deals: list[dict]) -> list[dict]:
    cutoff = date.today() - timedelta(days=7)
    out = []
    for d in deals:
        updated = d.get("updated_at")
        if hasattr(updated, "date"):
            updated = updated.date()
        if updated and updated < cutoff:
            out.append(d)
    return out


def run_investigation(
    org_id: str,
    user_id: str | None,
    prompt: str = "",
    trigger: str = "manual",
    capability: str | None = None,
) -> dict[str, Any]:
    refresh_from_operating_data(org_id)
    cap = capability or route_capability(prompt or "constraint")
    facts = {f["fact_key"]: f for f in list_facts(org_id)}
    data_mode = workspace_data_mode(org_id)
    sample_finding = (facts.get("sample_funnel_finding") or {}).get("fact_value") or {}
    live_records = source_record_count(org_id)
    if data_mode != "sample":
        sample_finding = {}
    if live_records:
        recompute_metrics(org_id)
    deals = _active_deals(org_id)
    stalled = _stalled(deals)
    idle = _idle(deals)
    stalled_value = sum(float(d.get("value") or 0) for d in stalled)
    idle_value = sum(float(d.get("value") or 0) for d in idle)
    pipeline_value = sum(float(d.get("value") or 0) for d in deals)
    unvalued = [d for d in deals if not d.get("value")]
    data_mode = workspace_data_mode(org_id)

    hypotheses = []
    if stalled:
        hypotheses.append({
            "statement": "Decision latency is the binding constraint: active deals lack a current dated next action.",
            "status": "supported",
            "rank": 1,
            "evidence": [{"deal_id": str(d["id"]), "title": d["title"], "value": float(d.get("value") or 0)} for d in stalled[:8]],
        })
    else:
        hypotheses.append({
            "statement": "Decision latency is the binding constraint.",
            "status": "rejected",
            "rank": 3,
            "evidence": [{"note": "Every active deal currently has a dated next action."}],
        })
    if deals and pipeline_value and stalled_value / max(pipeline_value, 1) >= 0.35:
        hypotheses.append({
            "statement": "A large share of pipeline value is sitting in stalled decisions, so conversion work will not move cash until those decisions move.",
            "status": "supported",
            "rank": 2,
            "evidence": [{"stalled_value": stalled_value, "pipeline_value": pipeline_value}],
        })
    else:
        hypotheses.append({
            "statement": "Stalled value dominates the pipeline.",
            "status": "rejected" if deals else "unknown",
            "rank": 4,
            "evidence": [{"stalled_value": stalled_value, "pipeline_value": pipeline_value}],
        })
    hypotheses.append({
        "statement": "The issue is a tracking or measurement gap rather than an operating constraint.",
        "status": "supported" if unvalued and len(unvalued) == len(deals) and deals else "rejected",
        "rank": 5,
        "evidence": [{"unvalued_deals": len(unvalued), "active_deals": len(deals)}],
    })
    finance = collections_snapshot(org_id)
    pipeline_live = pipeline_analysis(org_id)
    email = email_latency(org_id)
    finance_connected = bool((facts.get("finance_connected") or {}).get("fact_value", {}).get("value"))
    if finance.get("has_finance_records"):
        cash_constraint = finance["failed_payments"] > 0 or finance["ar_aging"].get("d90_plus", 0) > 0
        hypotheses.append({
            "statement": "Cash, ads, or accounting deterioration is the primary constraint.",
            "status": "supported" if cash_constraint else "rejected",
            "rank": 6,
            "evidence": [{
                "gross_collections": finance["gross_collections"],
                "net_collections": finance["net_collections"],
                "failed_payments": finance["failed_payments"],
                "ar_aging": finance["ar_aging"],
                "mrr": finance["mrr"],
            }],
        })
    else:
        hypotheses.append({
            "statement": "Cash, ads, or accounting deterioration is the primary constraint.",
            "status": "unknown",
            "rank": 6,
            "evidence": [{"note": "Accounting, bank, ads, and payment records are not present. This hypothesis cannot be confirmed or rejected from current sources.", "finance_connected": finance_connected}],
        })
    hypotheses.append({
        "statement": "Follow-up latency is the constraint: active deals have not moved in seven days.",
        "status": "supported" if idle else "rejected",
        "rank": 2,
        "evidence": [{"deal_id": str(d["id"]), "title": d["title"], "value": float(d.get("value") or 0)} for d in idle[:8]],
    })

    diagnosis = None
    if live_records:
        records = q("select record_type, payload from source_records where org_id = %s", (org_id,))
        evidence = evidence_from_records(records, metric_map(org_id))
        if evidence.get("applications_before") is not None or evidence.get("applications_after") is not None:
            diagnosis = diagnose_application_drop(evidence)
        else:
            metrics = metric_map(org_id)
            collections = finance.get("net_collections")
            if collections is None:
                collections = metrics.get("collections")
            spend = metrics.get("ad_spend")
            conversion = pipeline_live.get("win_rate") if pipeline_live.get("win_rate") is not None else metrics.get("stage_conversion")
            stalled_value = pipeline_live.get("stalled_value") or stalled_value
            competing = [
                {
                    "statement": "Collections moved independently of acquisition spend.",
                    "status": "supported" if collections and spend else "unknown",
                    "rank": 1,
                    "evidence": [{"collections": collections, "ad_spend": spend, "failed_payments": finance.get("failed_payments")}],
                },
                {
                    "statement": "Stage conversion is the binding constraint.",
                    "status": "supported" if conversion is not None and conversion < 0.2 else "unknown",
                    "rank": 2,
                    "evidence": [{"stage_conversion": conversion, "stalled_value": pipeline_live.get("stalled_value")}],
                },
                {
                    "statement": "Failed payments or aged receivables are suppressing cash.",
                    "status": "supported" if finance.get("failed_payments") or (finance.get("ar_aging") or {}).get("d90_plus") else "unknown" if not finance.get("has_finance_records") else "rejected",
                    "rank": 3,
                    "evidence": [{"failed_payments": finance.get("failed_payments"), "ar_aging": finance.get("ar_aging")}],
                },
                {
                    "statement": "Unanswered email threads are delaying conversion.",
                    "status": "supported" if email.get("unanswered_threads") else "unknown" if not email.get("has_gmail_records") else "rejected",
                    "rank": 4,
                    "evidence": [email],
                },
                {
                    "statement": "The current sources are insufficient to isolate a root cause.",
                    "status": "unknown" if not collections else "rejected",
                    "rank": 5,
                    "evidence": [{"source_records": live_records, "data_mode": data_mode}],
                },
            ]
            finding_bits = [
                f"Computed net collections {_money(collections)}.",
                f"Failed payments {_money(finance.get('failed_payments'))}.",
                f"Open receivables {_money(finance.get('ar_total'))}.",
                f"Stalled pipeline value {_money(pipeline_live.get('stalled_value'))}.",
            ]
            if email.get("has_gmail_records"):
                finding_bits.append(f"Unanswered email threads: {email.get('unanswered_threads')}.")
            diagnosis = {
                "binding_constraint": "live_metrics_review",
                "finding": " ".join(finding_bits) + " Competing explanations were scored from source records.",
                "hypotheses": competing,
                "impact_low": float(finance.get("failed_payments") or 0) + float(finance.get("ar_total") or 0) * 0.25 + float(pipeline_live.get("stalled_value") or 0) * 0.1,
                "impact_high": float(finance.get("failed_payments") or 0) + float(finance.get("ar_total") or 0) + float(pipeline_live.get("stalled_value") or 0) * 0.25,
                "confidence": 0.64,
            }

    if diagnosis:
        finding = diagnosis["finding"]
        constraint = diagnosis["binding_constraint"]
        impact_low = float(diagnosis.get("impact_low") or 0)
        impact_high = float(diagnosis.get("impact_high") or 0)
        confidence = float(diagnosis.get("confidence") or 0.55)
        hypotheses = diagnosis["hypotheses"]
        data_mode = workspace_data_mode(org_id)
    elif data_mode == "sample" and sample_finding.get("finding"):
        finding = sample_finding["finding"]
        constraint = sample_finding.get("constraint") or "mobile_funnel_dropoff"
        impact_low = float(sample_finding.get("impact_low") or 40000)
        impact_high = float(sample_finding.get("impact_high") or 65000)
        confidence = 0.62
        hypotheses = [
            {
                "statement": "Mobile qualified applications declined after a funnel release, reducing collections while ad spend stayed stable.",
                "status": "supported",
                "rank": 1,
                "evidence": [{"source": "sample.funnel", "note": "Sample workspace. Not a live analytics connection."}],
            },
            {
                "statement": "Sales conversion deteriorated and is the primary cause of the collection decline.",
                "status": "rejected",
                "rank": 2,
                "evidence": [{"source": "sample.crm", "note": "Sample sales conversion held steady."}],
            },
            {
                "statement": "The decline is a tracking-only failure rather than lost applications.",
                "status": "unknown",
                "rank": 3,
                "evidence": [{"source": "sample.analytics", "note": "Live GA4 and CRM reconciliation require authorized connections."}],
            },
            {
                "statement": "A shift in traffic mix explains the collection decline.",
                "status": "rejected",
                "rank": 4,
                "evidence": [{"source": "sample.ads", "note": "Sample ad spend remained stable."}],
            },
        ]
    elif not deals:
        finding = "No active operating records are available, so DealFlow cannot yet identify a material constraint from connected data."
        constraint = "insufficient_operating_data"
        impact_low = impact_high = 0
        confidence = 0.35
    elif stalled:
        finding = (
            f"{len(stalled)} of {len(deals)} active deals are missing a current next action or are overdue. "
            f"Those deals carry {_money(stalled_value)} of recorded pipeline value. "
            "This is pipeline exposure, not collected cash."
        )
        constraint = "stalled_decisions"
        impact_low = round(stalled_value * 0.15, 2)
        impact_high = round(stalled_value * 0.40, 2)
        confidence = 0.72 if data_mode == "live" else 0.55
    elif idle:
        finding = (
            f"{len(idle)} of {len(deals)} active deals have not moved in seven days, "
            f"carrying {_money(idle_value)} of recorded pipeline value. "
            "Heartbeat dates are present, so the competing explanation is follow-up latency rather than a missing next action. "
            "This is pipeline exposure, not collected cash."
        )
        constraint = "idle_follow_up"
        impact_low = round(idle_value * 0.10, 2)
        impact_high = round(idle_value * 0.30, 2)
        confidence = 0.64 if data_mode == "live" else 0.5
    else:
        finding = (
            f"Active pipeline has {len(deals)} deals totaling {_money(pipeline_value)} with current next actions. "
            "The next investigation should look at conversion quality and unconnected finance data."
        )
        constraint = "monitor_conversion"
        impact_low = impact_high = 0
        confidence = 0.5

    title = {
        "sales": "Sales constraint investigation",
        "finance": "Financial visibility investigation",
        "operations": "Operating cadence investigation",
        "marketing": "Demand and funnel investigation",
        "strategy": "Binding constraint investigation",
    }.get(cap, "Business investigation")

    inv = q1(
        """
        insert into investigations (
          org_id, created_by, title, capability, trigger, status, finding, binding_constraint,
          impact_low, impact_high, impact_unit, confidence, evidence, data_mode, review_at
        ) values (%s, %s, %s, %s, %s, 'prepared', %s, %s, %s, %s, 'usd_pipeline', %s, %s, %s, %s)
        returning *
        """,
        (
            org_id, user_id, title, cap, trigger, finding, constraint,
            impact_low, impact_high, confidence,
            jsonb([
                {"source": "dealflow.pipeline", "active_deals": len(deals), "pipeline_value": pipeline_value},
                {"source": "dealflow.heartbeat", "stalled_deals": len(stalled), "stalled_value": stalled_value},
                {"source": "dealflow.activity", "idle_deals": len(idle), "idle_value": idle_value},
                {"source": "dealflow.connections", "finance": finance, "email": email, "pipeline": {"stalled_count": pipeline_live.get("stalled_count")}},
                {"source": "sample.funnel", "sample_finding": bool(data_mode == "sample" and sample_finding.get("finding"))},
            ]),
            data_mode, date.today() + timedelta(days=7),
        ),
    )

    stored_hyps = []
    for h in hypotheses:
        stored_hyps.append(q1(
            """
            insert into hypotheses (org_id, investigation_id, statement, status, evidence, rank)
            values (%s, %s, %s, %s, %s, %s) returning *
            """,
            (org_id, inv["id"], h["statement"], h["status"], jsonb(h["evidence"]), h["rank"]),
        ))

    rec = None
    approval = None
    focus_pool = stalled or idle
    sample_funnel = data_mode == "sample" and bool(sample_finding.get("finding"))
    funnel_constraint = constraint in {"mobile_funnel_dropoff", "application_drop", "mobile_form_release"}
    if sample_funnel or funnel_constraint:
        intervention = (
            "Reproduce the mobile form validation failure, reconcile analytics with CRM, and prepare a fix. "
            "Do not deploy a live website change without approval. Success is restored mobile qualified applications "
            "and collected revenue against the historical rate."
        )
        rec = q1(
            """
            insert into recommendations (
              org_id, investigation_id, title, intervention, owner_label, success_metric, review_at, requires_approval, status
            ) values (%s, %s, %s, %s, %s, %s, %s, true, 'prepared') returning *
            """,
            (
                org_id, inv["id"], "Prepare the mobile funnel fix", intervention,
                "Owner",
                "Mobile qualified applications and collected revenue",
                date.today() + timedelta(days=7),
            ),
        )
        approval = q1(
            """
            insert into approvals (
              org_id, recommendation_id, requested_by, action_type, action_payload, scope, consequences, status
            ) values (%s, %s, %s, 'create_task', %s, %s, %s, 'pending') returning *
            """,
            (
                org_id, rec["id"], user_id,
                jsonb({"title": "Reproduce mobile funnel form failure and prepare the fix", "due_in_days": 2}),
                "Create an internal task to reproduce the funnel failure and prepare the fix.",
                "Creates a workspace task. Does not change a live website, send email, or move money.",
            ),
        )
    elif diagnosis and (float(finance.get("ar_total") or 0) > 0 or float(finance.get("failed_payments") or 0) > 0):
        ar_total = float(finance.get("ar_total") or 0)
        failed = float(finance.get("failed_payments") or 0)
        intervention = (
            f"Review {_money(ar_total)} of open receivables and {_money(failed)} of failed payments, "
            "then prepare collection follow-up. Success is a dated owner action on each unpaid invoice. "
            "This is recorded exposure, not collected cash."
        )
        rec = q1(
            """
            insert into recommendations (
              org_id, investigation_id, title, intervention, owner_label, success_metric, review_at, requires_approval, status
            ) values (%s, %s, %s, %s, %s, %s, %s, true, 'prepared') returning *
            """,
            (
                org_id, inv["id"], "Prepare collections follow-up", intervention,
                "Owner",
                "Open receivables and failed payments with a dated next action",
                date.today() + timedelta(days=7),
            ),
        )
        approval = q1(
            """
            insert into approvals (
              org_id, recommendation_id, requested_by, action_type, action_payload, scope, consequences, status
            ) values (%s, %s, %s, 'create_task', %s, %s, %s, 'pending') returning *
            """,
            (
                org_id, rec["id"], user_id,
                jsonb({"title": "Follow up on open receivables and failed payments", "due_in_days": 2}),
                "Create an internal task to follow up on open receivables and failed payments.",
                "Creates a workspace task. Does not send email, move money, or change a live website.",
            ),
        )
    elif focus_pool:
        focus = focus_pool[0]
        remaining = max(len(focus_pool) - 1, 0)
        intervention = (
            f"Assign a dated next action on {focus['title']} and clear the remaining {remaining} constrained deals "
            "in owner order. Success is a recorded follow-up or stage movement within seven days."
        )
        rec = q1(
            """
            insert into recommendations (
              org_id, investigation_id, title, intervention, owner_label, success_metric, review_at, requires_approval, status
            ) values (%s, %s, %s, %s, %s, %s, %s, true, 'prepared') returning *
            """,
            (
                org_id, inv["id"], f"Clear stalled decision: {focus['title']}", intervention,
                focus.get("owner") or "Deal owner",
                "Stalled deal count and pipeline value with a current next action",
                date.today() + timedelta(days=7),
            ),
        )
        approval = q1(
            """
            insert into approvals (
              org_id, recommendation_id, requested_by, action_type, action_payload, scope, consequences, status
            ) values (%s, %s, %s, 'set_next_action', %s, %s, %s, 'pending') returning *
            """,
            (
                org_id, rec["id"], user_id,
                jsonb({
                    "deal_id": str(focus["id"]),
                    "next_action": f"Owner decision and dated next step for {focus['title']}",
                    "due_in_days": 1,
                }),
                f"Write a next action on deal {focus['title']} inside this workspace.",
                "Updates the deal heartbeat. Does not send email, move money, or change a live website.",
            ),
        )

    if provider_status()["active"] != "grounded" and user_id:
        synthesized = _synthesize(org_id, user_id, finding, hypotheses, finance, pipeline_live, data_mode)
        if synthesized:
            execute(
                "update investigations set finding = %s, updated_at = now() where id = %s and org_id = %s",
                (synthesized, inv["id"], org_id),
            )

    record(org_id, user_id, "investigation.prepared", {"investigation_id": str(inv["id"]), "capability": cap})
    return get_investigation(org_id, str(inv["id"]))


def _synthesize(org_id: str, user_id: str, finding: str, hypotheses: list[dict], finance: dict, pipeline: dict, data_mode: str) -> str | None:
    try:
        result = complete_chat(
            org_id, user_id,
            system=(
                "You are DealFlow investigation synthesis. Use only the computed facts provided. "
                "Separate confirmed facts from assumptions. Do not invent dollar amounts. "
                "If data is missing, say so. Keep the sample $40,000 to $65,000 story out of non-sample workspaces."
            ),
            messages=[{
                "role": "user",
                "content": (
                    f"Data mode: {data_mode}\nDeterministic finding: {finding}\n"
                    f"Finance: {finance}\nPipeline: {pipeline}\nHypotheses: {hypotheses}"
                ),
            }],
            max_tokens=4000,
        )
        text = (result.get("text") or "").strip()
        if text and "40000" not in text.replace(",", "") and "$40,000" not in text:
            return text
        return text or None
    except Exception:
        return None


def get_investigation(org_id: str, investigation_id: str) -> dict[str, Any] | None:
    inv = q1("select * from investigations where id = %s and org_id = %s", (investigation_id, org_id))
    if not inv:
        return None
    inv["hypotheses"] = q(
        "select * from hypotheses where investigation_id = %s and org_id = %s order by rank, statement",
        (investigation_id, org_id),
    )
    inv["recommendations"] = q(
        "select * from recommendations where investigation_id = %s and org_id = %s",
        (investigation_id, org_id),
    )
    rec_ids = [r["id"] for r in inv["recommendations"]]
    inv["approvals"] = []
    if rec_ids:
        inv["approvals"] = q(
            "select * from approvals where org_id = %s and recommendation_id = any(%s)",
            (org_id, rec_ids),
        )
    return inv


def list_investigations(org_id: str) -> list[dict]:
    return q(
        "select * from investigations where org_id = %s order by created_at desc limit 50",
        (org_id,),
    )


def latest_finding(org_id: str) -> dict | None:
    return q1(
        "select * from investigations where org_id = %s order by created_at desc limit 1",
        (org_id,),
    )


def current_finding(org_id: str, user_id: str | None = None) -> dict:
    """Return the latest finding, recomputing when workspace data mode has changed."""
    latest = latest_finding(org_id)
    mode = workspace_data_mode(org_id)
    stale = (
        not latest
        or latest.get("data_mode") != mode
        or (
            latest.get("binding_constraint") == "insufficient_operating_data"
            and mode != "none"
        )
    )
    if stale:
        return run_investigation(org_id, user_id, prompt="binding constraint", trigger="home")
    return get_investigation(org_id, str(latest["id"])) or dict(latest)
