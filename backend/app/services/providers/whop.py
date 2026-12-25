"""Whop: memberships, payments, churn and cancellations."""
from __future__ import annotations

from .common import as_float, bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

PAGE_SIZE = 50


def _paginate(token: str, path: str) -> list[dict]:
    rows: list[dict] = []
    page = 1
    for _ in range(MAX_PAGES):
        body = request_json(
            "GET",
            f"https://api.whop.com/api/v5/{path}",
            headers=bearer(token),
            params={"per": PAGE_SIZE, "page": page},
        )
        chunk = body.get("data") or body.get(path) or []
        if isinstance(chunk, dict):
            chunk = chunk.get("data") or []
        rows.extend(chunk)
        pagination = body.get("pagination") or {}
        if not chunk or page >= int(pagination.get("total_page") or pagination.get("total_pages") or page):
            if len(chunk) < PAGE_SIZE:
                break
        if len(chunk) < PAGE_SIZE:
            break
        page += 1
    return rows


def fetch_whop_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    records: list[dict] = []
    cancelled = 0
    active = 0
    for item in _paginate(token, "memberships"):
        status = str(item.get("status") or "").lower()
        if status in {"canceled", "cancelled", "expired"}:
            cancelled += 1
        if status in {"active", "trialing", "completed"}:
            active += 1
        records.append(record("membership", item.get("id"), {
            "status": item.get("status"),
            "product_id": item.get("product_id") or item.get("product"),
            "user_id": item.get("user_id") or item.get("user"),
            "expires_at": item.get("expires_at") or item.get("renewal_period_end"),
            "cancel_at_period_end": item.get("cancel_at_period_end"),
            "created": item.get("created_at"),
        }))
        if status in {"canceled", "cancelled"}:
            records.append(record("cancellation", f"cancel:{item.get('id')}", {
                "membership_id": item.get("id"),
                "status": status,
                "created": item.get("canceled_at") or item.get("updated_at"),
            }))
    for item in _paginate(token, "payments"):
        amount = as_float(item.get("final_amount") or item.get("amount") or item.get("subtotal"))
        records.append(record("payment", item.get("id"), {
            "amount": amount,
            "status": item.get("status") or ("paid" if item.get("paid") else item.get("status")),
            "currency": item.get("currency") or "usd",
            "membership_id": item.get("membership_id") or item.get("membership"),
            "created": item.get("created_at") or item.get("paid_at"),
            "refunded": item.get("refunded"),
        }))
    total = active + cancelled
    records.append(record("churn_metrics", "whop:churn", {
        "active_memberships": active,
        "cancelled_memberships": cancelled,
        "churn_rate": round(cancelled / total, 4) if total else 0.0,
    }))
    return records, next_cursor("whop", cursor, active=active, cancelled=cancelled)
