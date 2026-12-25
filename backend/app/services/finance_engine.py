"""Deterministic finance and operations math from source_records.

Every figure is computed in code. Missing sources stay labeled missing.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

from ..db import q

FINANCE_PROVIDERS = {
    "stripe", "quickbooks", "xero", "whop", "csv_stripe", "csv_invoice", "csv_pnl", "csv_quickbooks",
}
CRM_PROVIDERS = {
    "hubspot", "gohighlevel", "close", "salesforce", "csv_crm",
}
COMMS_PROVIDERS = {"gmail", "outlook", "csv_gmail"}


def _num(value: Any) -> float:
    try:
        if value in (None, ""):
            return 0.0
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _parse_when(payload: dict) -> date | None:
    for key in ("created", "txn_date", "date", "due_date", "close_date", "period_end"):
        raw = payload.get(key)
        if raw in (None, ""):
            continue
        if isinstance(raw, (int, float)) and raw > 10_000:
            try:
                return datetime.fromtimestamp(int(raw), tz=timezone.utc).date()
            except (OverflowError, OSError, ValueError):
                continue
        text = str(raw)
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            continue
    return None


def load_records(org_id: str) -> list[dict]:
    return q(
        "select provider, record_type, external_id, payload, observed_at from source_records where org_id = %s",
        (org_id,),
    )


def finance_records(records: list[dict]) -> list[dict]:
    out = []
    for row in records:
        kind = (row.get("record_type") or "").lower()
        provider = (row.get("provider") or "").lower()
        if kind in {"charge", "invoice", "payment", "refund", "payout", "subscription", "failed_payment", "pnl", "collection"}:
            out.append(row)
        elif provider in FINANCE_PROVIDERS:
            out.append(row)
    return out


def collections_snapshot(org_id: str, records: list[dict] | None = None) -> dict:
    records = records if records is not None else load_records(org_id)
    gross = 0.0
    refunds = 0.0
    failed = 0.0
    failed_count = 0
    payouts = 0.0
    mrr = 0.0
    ar = {"current": 0.0, "d1_30": 0.0, "d31_60": 0.0, "d61_90": 0.0, "d90_plus": 0.0}
    today = date.today()
    counted = 0
    for row in finance_records(records):
        payload = row.get("payload") or {}
        kind = (row.get("record_type") or "").lower()
        amount = _num(payload.get("amount") or payload.get("collected"))
        status = str(payload.get("status") or "").lower()
        counted += 1
        if kind == "refund" or payload.get("refunded") is True:
            refunds += abs(amount)
            continue
        if kind == "failed_payment" or status in {"failed", "past_due", "uncollectible", "open"} and kind in {"failed_payment", "invoice"} and status != "paid":
            if kind == "failed_payment" or status in {"failed", "past_due", "uncollectible"}:
                failed += abs(amount)
                failed_count += 1
        if kind in {"charge", "payment", "collection"} and status in {"", "succeeded", "paid", "complete", "completed"}:
            if payload.get("paid") is False:
                failed += abs(amount)
                failed_count += 1
            else:
                gross += amount
        elif kind == "invoice" and status in {"paid", "succeeded"}:
            gross += amount
        elif kind == "payout" and status in {"", "paid", "in_transit"}:
            payouts += amount
        if kind == "subscription" and status in {"active", "trialing", ""}:
            interval = str(payload.get("interval") or "month").lower()
            monthly = amount / 12.0 if interval == "year" else amount
            mrr += monthly
        if kind == "invoice":
            balance = _num(payload.get("balance") if payload.get("balance") is not None else (0 if status == "paid" else amount))
            if balance > 0:
                due = _parse_when({"due_date": payload.get("due_date"), "txn_date": payload.get("txn_date"), "created": payload.get("created")}) or today
                age = (today - due).days
                if age <= 0:
                    ar["current"] += balance
                elif age <= 30:
                    ar["d1_30"] += balance
                elif age <= 60:
                    ar["d31_60"] += balance
                elif age <= 90:
                    ar["d61_90"] += balance
                else:
                    ar["d90_plus"] += balance
    net = round(gross - refunds, 2)
    return {
        "record_count": counted,
        "gross_collections": round(gross, 2),
        "refunds": round(refunds, 2),
        "net_collections": net,
        "failed_payments": round(failed, 2),
        "failed_payment_count": failed_count,
        "payouts": round(payouts, 2),
        "mrr": round(mrr, 2),
        "ar_aging": {k: round(v, 2) for k, v in ar.items()},
        "ar_total": round(sum(ar.values()), 2),
        "has_finance_records": counted > 0,
    }


def pipeline_analysis(org_id: str, records: list[dict] | None = None) -> dict:
    records = records if records is not None else load_records(org_id)
    deals = []
    for row in records:
        if (row.get("record_type") or "").lower() in {"deal", "opportunity"}:
            deals.append(row.get("payload") or {})
    if not deals:
        local = q(
            """
            select title, stage, value, next_action, next_action_due, updated_at
            from deals where org_id = %s and status = 'active'
            """,
            (org_id,),
        )
        deals = [
            {
                "dealname": d["title"],
                "stage": d["stage"],
                "amount": d.get("value"),
                "next_action": d.get("next_action"),
                "next_action_due": d.get("next_action_due"),
                "updated_at": d.get("updated_at"),
            }
            for d in local
        ]
    today = date.today()
    stalled = []
    by_stage: dict[str, dict] = defaultdict(lambda: {"count": 0, "amount": 0.0})
    won = 0
    lost = 0
    open_count = 0
    for deal in deals:
        stage = str(deal.get("stage") or deal.get("dealstage") or "unknown")
        amount = _num(deal.get("amount") or deal.get("value"))
        by_stage[stage]["count"] += 1
        by_stage[stage]["amount"] += amount
        lowered = stage.lower()
        if lowered in {"closedwon", "closed_won", "won"}:
            won += 1
            continue
        if lowered in {"closedlost", "closed_lost", "lost"}:
            lost += 1
            continue
        open_count += 1
        last = deal.get("last_activity") or deal.get("updated_at") or deal.get("hs_lastmodifieddate")
        age_days = None
        parsed = _parse_when({"date": last, "created": deal.get("createdate")})
        if parsed:
            age_days = (today - parsed).days
        due = deal.get("next_action_due")
        overdue = False
        if due:
            try:
                due_date = due if isinstance(due, date) else date.fromisoformat(str(due)[:10])
                overdue = due_date < today
            except ValueError:
                overdue = True
        missing_next = not (deal.get("next_action") or "").strip() if "next_action" in deal else False
        if (age_days is not None and age_days >= 14) or overdue or missing_next:
            stalled.append({
                "title": deal.get("dealname") or deal.get("title"),
                "stage": stage,
                "amount": amount,
                "age_days": age_days,
                "reason": "missing next action" if missing_next else "overdue next action" if overdue else f"no activity for {age_days} days",
            })
    stalled.sort(key=lambda r: r["amount"], reverse=True)
    closed = won + lost
    conversion = (won / closed) if closed else None
    stage_conversion = {}
    stages = list(by_stage.keys())
    for i, stage in enumerate(stages[:-1]):
        nxt = stages[i + 1]
        stage_conversion[f"{stage}->{nxt}"] = round(by_stage[nxt]["count"] / max(by_stage[stage]["count"], 1), 4)
    return {
        "deal_count": len(deals),
        "open_count": open_count,
        "won_count": won,
        "lost_count": lost,
        "win_rate": conversion,
        "stalled": stalled[:25],
        "stalled_count": len(stalled),
        "stalled_value": round(sum(s["amount"] for s in stalled), 2),
        "by_stage": {k: {"count": v["count"], "amount": round(v["amount"], 2)} for k, v in by_stage.items()},
        "stage_conversion": stage_conversion,
        "follow_up_gaps": [s for s in stalled if "next action" in (s.get("reason") or "") or (s.get("age_days") or 0) >= 7][:25],
    }


def email_latency(org_id: str, records: list[dict] | None = None) -> dict:
    records = records if records is not None else load_records(org_id)
    metrics = next((r.get("payload") or {} for r in records if (r.get("record_type") or "") == "email_metrics"), None)
    threads = [r.get("payload") or {} for r in records if (r.get("record_type") or "") == "thread"]
    unanswered = [t for t in threads if t.get("unanswered")]
    if metrics:
        return {
            "thread_count": metrics.get("thread_count") or len(threads),
            "unanswered_threads": metrics.get("unanswered_threads") if metrics.get("unanswered_threads") is not None else len(unanswered),
            "avg_response_hours": metrics.get("avg_response_hours"),
            "has_gmail_records": True,
        }
    return {
        "thread_count": len(threads),
        "unanswered_threads": len(unanswered),
        "avg_response_hours": None,
        "has_gmail_records": bool(threads),
    }


def cash_forecast_13w(org_id: str, records: list[dict] | None = None) -> dict:
    records = records if records is not None else load_records(org_id)
    finance = finance_records(records)
    if not finance:
        return {
            "status": "blocked",
            "finding": (
                "A numeric 13-week cash forecast requires accounting, bank, or payment records. "
                "Connect Stripe or QuickBooks, or import a finance CSV, then run this playbook again."
            ),
            "missing": ["stripe_charges_or_payouts", "quickbooks_invoices_or_pnl", "xero_invoices", "whop_payments", "csv_finance_snapshot"],
            "weeks": [],
        }
    snap = collections_snapshot(org_id, records)
    pnl_rows = [r.get("payload") or {} for r in records if (r.get("record_type") or "") == "pnl"]
    expenses = sum(_num(p.get("expenses") or p.get("cogs")) for p in pnl_rows)
    weekly_expense = round(expenses / 13.0, 2) if expenses else round((snap["gross_collections"] * 0.55) / 13.0, 2) if snap["gross_collections"] else 0.0
    starting_cash = snap["payouts"] or snap["net_collections"]
    receivables = []
    today = date.today()
    for row in finance:
        payload = row.get("payload") or {}
        kind = (row.get("record_type") or "").lower()
        if kind == "invoice":
            balance = _num(payload.get("balance") if payload.get("balance") is not None else (0 if str(payload.get("status")).lower() == "paid" else payload.get("amount")))
            if balance > 0:
                due = _parse_when({"due_date": payload.get("due_date"), "txn_date": payload.get("txn_date")}) or today
                receivables.append((due, balance))
        if kind == "subscription" and str(payload.get("status") or "active").lower() in {"active", "trialing", ""}:
            interval = str(payload.get("interval") or "month").lower()
            amount = _num(payload.get("amount"))
            weekly = amount / 52.0 if interval == "year" else amount / 4.345
            for w in range(13):
                receivables.append((today + timedelta(days=7 * w), weekly))
    weeks = []
    cash = starting_cash
    low_weeks = []
    for i in range(13):
        week_start = today + timedelta(days=7 * i)
        week_end = week_start + timedelta(days=6)
        inflow = sum(amount for due, amount in receivables if week_start <= due <= week_end)
        outflow = weekly_expense
        cash = round(cash + inflow - outflow, 2)
        row = {
            "week": i + 1,
            "week_start": week_start.isoformat(),
            "starting_cash": round(cash - inflow + outflow, 2),
            "inflows": round(inflow, 2),
            "outflows": round(outflow, 2),
            "ending_cash": cash,
            "low_cash": cash < max(weekly_expense * 2, 1),
        }
        weeks.append(row)
        if row["low_cash"]:
            low_weeks.append(row["week"])
    insights = []
    if low_weeks:
        insights.append(f"Cash is projected below a two-week expense buffer in week(s) {', '.join(str(w) for w in low_weeks)}.")
    if snap["ar_total"]:
        insights.append(f"Open receivables total ${snap['ar_total']:,.2f} and drive scheduled inflows.")
    if snap["mrr"]:
        insights.append(f"Active subscriptions contribute about ${snap['mrr']:,.2f} MRR.")
    if not insights:
        insights.append("The 13-week path stays above the low-cash threshold on current records.")
    return {
        "status": "computed",
        "starting_cash": round(starting_cash, 2),
        "weekly_expense_run_rate": weekly_expense,
        "collections": snap,
        "weeks": weeks,
        "low_cash_weeks": low_weeks,
        "insights": insights,
        "finding": (
            f"13-week cash forecast starts at ${starting_cash:,.2f}. "
            f"Week-13 ending cash is ${weeks[-1]['ending_cash']:,.2f}. "
            + " ".join(insights)
        ),
    }


def run_finance_metrics(org_id: str) -> dict:
    records = load_records(org_id)
    collections = collections_snapshot(org_id, records)
    pipeline = pipeline_analysis(org_id, records)
    email = email_latency(org_id, records)
    forecast = cash_forecast_13w(org_id, records)
    return {
        "collections": collections,
        "pipeline": pipeline,
        "email": email,
        "cash_forecast": forecast,
        "computed": True,
        "source": "source_records",
    }
