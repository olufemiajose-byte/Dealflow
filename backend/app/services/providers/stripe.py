"""Stripe deep ingestion: charges, invoices, subscriptions, payouts, refunds, failed payments."""
from __future__ import annotations

from typing import Any

from .http import MAX_PAGES, request_json

PAGE_SIZE = 100
RESOURCES = (
    ("charges", "charge"),
    ("invoices", "invoice"),
    ("subscriptions", "subscription"),
    ("payouts", "payout"),
    ("refunds", "refund"),
)


def _cents(value: Any) -> float:
    try:
        return round(float(value or 0) / 100.0, 2)
    except (TypeError, ValueError):
        return 0.0


def _normalize(record_type: str, item: dict) -> dict:
    amount = item.get("amount")
    if record_type == "invoice":
        amount = item.get("amount_paid") if item.get("status") == "paid" else item.get("amount_due")
    if record_type == "subscription":
        items = ((item.get("items") or {}).get("data") or [])
        unit = 0
        for line in items:
            price = line.get("price") or {}
            unit += int(price.get("unit_amount") or 0) * int(line.get("quantity") or 1)
        amount = unit
    payload = {
        "amount": _cents(amount),
        "currency": item.get("currency") or "usd",
        "status": item.get("status"),
        "created": item.get("created"),
        "customer_id": item.get("customer"),
        "description": item.get("description") or item.get("statement_descriptor"),
        "paid": item.get("paid"),
        "refunded": item.get("refunded"),
        "failure_code": item.get("failure_code"),
        "failure_message": item.get("failure_message"),
        "due_date": item.get("due_date"),
        "period_end": item.get("period_end") or ((item.get("lines") or {}).get("data") or [{}])[0].get("period", {}).get("end")
        if record_type == "invoice" else item.get("current_period_end"),
        "interval": None,
    }
    if record_type == "subscription":
        items = ((item.get("items") or {}).get("data") or [])
        if items:
            payload["interval"] = ((items[0].get("price") or {}).get("recurring") or {}).get("interval")
        payload["current_period_end"] = item.get("current_period_end")
        payload["cancel_at_period_end"] = item.get("cancel_at_period_end")
    if record_type == "payout":
        payload["arrival_date"] = item.get("arrival_date")
        payload["amount"] = _cents(item.get("amount"))
    return {
        "record_type": record_type,
        "external_id": str(item.get("id")),
        "payload": payload,
        "created": item.get("created") or 0,
    }


def _list_resource(api_key: str, resource: str, created_gte: int | None, starting_after: str | None) -> tuple[list[dict], str | None, bool]:
    params: dict[str, Any] = {"limit": PAGE_SIZE}
    if created_gte:
        params["created[gte]"] = int(created_gte)
    if starting_after:
        params["starting_after"] = starting_after
    body = request_json(
        "GET",
        f"https://api.stripe.com/v1/{resource}",
        auth=(api_key, ""),
        params=params,
    )
    data = body.get("data") or []
    next_cursor = data[-1]["id"] if data and body.get("has_more") else None
    return data, next_cursor, not bool(body.get("has_more"))


def fetch_stripe_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    api_key = creds.get("api_key") or creds.get("access_token")
    if not api_key:
        return [], cursor or {}
    cursor = dict(cursor or {})
    created_gte = cursor.get("created_gte")
    records: list[dict] = []
    max_created = int(created_gte or 0)
    for resource, record_type in RESOURCES:
        starting_after = None
        for _ in range(MAX_PAGES):
            page, starting_after, done = _list_resource(api_key, resource, created_gte, starting_after)
            for item in page:
                row = _normalize(record_type, item)
                records.append(row)
                max_created = max(max_created, int(row.get("created") or 0))
                if record_type == "charge" and (item.get("status") == "failed" or item.get("paid") is False):
                    failed = dict(row)
                    failed["record_type"] = "failed_payment"
                    failed["external_id"] = f"failed:{item.get('id')}"
                    records.append(failed)
            if done:
                break
    # Failed invoices (open / uncollectible / past_due-like)
    starting_after = None
    for _ in range(MAX_PAGES):
        params: dict[str, Any] = {"limit": PAGE_SIZE, "status": "open"}
        if created_gte:
            params["created[gte]"] = int(created_gte)
        if starting_after:
            params["starting_after"] = starting_after
        body = request_json("GET", "https://api.stripe.com/v1/invoices", auth=(api_key, ""), params=params)
        data = body.get("data") or []
        for item in data:
            row = _normalize("failed_payment", item)
            row["external_id"] = f"invoice_open:{item.get('id')}"
            row["payload"]["status"] = item.get("status") or "open"
            records.append(row)
            max_created = max(max_created, int(item.get("created") or 0))
        if not body.get("has_more") or not data:
            break
        starting_after = data[-1]["id"]
    next_cursor = {"created_gte": max_created or created_gte, "provider": "stripe"}
    return records, next_cursor
