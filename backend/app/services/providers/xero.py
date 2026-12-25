"""Xero: invoices, payments, accounts, and P&L."""
from __future__ import annotations

from fastapi import HTTPException

from .common import as_float, bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

PAGE_SIZE = 100
API = "https://api.xero.com/api.xro/2.0"


def _headers(token: str, tenant_id: str) -> dict:
    return bearer(token, {"Xero-tenant-id": tenant_id, "Accept": "application/json"})


def _paginate(token: str, tenant_id: str, path: str, key: str) -> list[dict]:
    rows: list[dict] = []
    page = 1
    for _ in range(MAX_PAGES):
        body = request_json("GET", f"{API}/{path}", headers=_headers(token, tenant_id), params={"page": page})
        chunk = body.get(key) or []
        rows.extend(chunk)
        if len(chunk) < PAGE_SIZE:
            break
        page += 1
    return rows


def fetch_xero_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    tenant_id = creds.get("tenant_id") or creds.get("xero_tenant_id")
    if not tenant_id:
        connections = request_json(
            "GET",
            "https://api.xero.com/connections",
            headers=bearer(token, {"Accept": "application/json"}),
        )
        if isinstance(connections, list) and connections:
            tenant_id = connections[0].get("tenantId")
        elif isinstance(connections, dict):
            rows = connections.get("connections") or connections.get("data") or []
            if rows:
                tenant_id = rows[0].get("tenantId")
    if not tenant_id:
        raise HTTPException(409, "Xero tenant id is missing. Reconnect Xero.")
    records: list[dict] = []
    for item in _paginate(token, tenant_id, "Invoices", "Invoices"):
        amount = as_float(item.get("Total"))
        due = as_float(item.get("AmountDue"))
        records.append(record("invoice", item.get("InvoiceID"), {
            "amount": amount,
            "balance": due,
            "status": str(item.get("Status") or "").lower(),
            "customer_name": ((item.get("Contact") or {}).get("Name")),
            "txn_date": item.get("DateString") or item.get("Date"),
            "due_date": item.get("DueDateString") or item.get("DueDate"),
            "doc_number": item.get("InvoiceNumber"),
            "currency": item.get("CurrencyCode") or "USD",
            "type": item.get("Type"),
        }))
    for item in _paginate(token, tenant_id, "Payments", "Payments"):
        records.append(record("payment", item.get("PaymentID"), {
            "amount": as_float(item.get("Amount")),
            "status": str(item.get("Status") or "paid").lower(),
            "txn_date": item.get("Date"),
            "invoice_id": ((item.get("Invoice") or {}).get("InvoiceID")),
        }))
    for item in _paginate(token, tenant_id, "Accounts", "Accounts"):
        records.append(record("account", item.get("AccountID"), {
            "name": item.get("Name"),
            "account_type": item.get("Type"),
            "code": item.get("Code"),
            "status": item.get("Status"),
        }))
    report = request_json("GET", f"{API}/Reports/ProfitAndLoss", headers=_headers(token, tenant_id))
    income = expenses = cogs = 0.0
    for report_row in ((report.get("Reports") or [{}])[0].get("Rows") or []):
        title = str(report_row.get("Title") or report_row.get("RowType") or "").lower()
        for line in report_row.get("Rows") or []:
            cells = line.get("Cells") or []
            if len(cells) < 2:
                continue
            label = str(cells[0].get("Value") or "").lower()
            value = as_float(cells[-1].get("Value"))
            if "income" in title or "revenue" in label:
                income += value
            elif "cost of sales" in title or "cogs" in label:
                cogs += value
            elif "expense" in title or "operating" in title:
                expenses += value
    records.append(record("pnl", f"pnl:{tenant_id}", {
        "revenue": income,
        "cogs": cogs,
        "expenses": expenses,
        "amount": income,
        "source": "xero.profit_and_loss",
    }))
    return records, next_cursor("xero", cursor, tenant_id=tenant_id)
