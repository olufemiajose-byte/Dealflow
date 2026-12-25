"""QuickBooks Online: token-backed paginated invoices, payments, accounts, and P&L."""
from __future__ import annotations

from typing import Any
from urllib.parse import quote

from .http import MAX_PAGES, request_json

PAGE_SIZE = 100
QBO_BASE = "https://quickbooks.api.intuit.com/v3/company"


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def _query(token: str, realm_id: str, statement: str) -> dict:
    url = f"{QBO_BASE}/{realm_id}/query?query={quote(statement)}&minorversion=65"
    return request_json("GET", url, headers=_headers(token))


def _amount(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def fetch_quickbooks_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = creds.get("access_token")
    realm_id = creds.get("realm_id") or creds.get("realmId")
    if not token or not realm_id:
        return [], cursor or {}
    cursor = dict(cursor or {})
    start_from = int(cursor.get("start_position") or 1)
    records: list[dict] = []

    for entity, record_type in (("Invoice", "invoice"), ("Payment", "payment"), ("Account", "account")):
        start = 1 if entity == "Account" else start_from
        for _ in range(MAX_PAGES):
            statement = f"select * from {entity} startposition {start} maxresults {PAGE_SIZE}"
            body = _query(token, realm_id, statement)
            query = body.get("QueryResponse") or {}
            rows = query.get(entity) or []
            for item in rows:
                payload = {
                    "amount": _amount(item.get("TotalAmt") or item.get("Amount") or item.get("CurrentBalance")),
                    "balance": _amount(item.get("Balance")),
                    "status": "paid" if _amount(item.get("Balance")) == 0 and record_type == "invoice" else item.get("TxnStatus") or item.get("AccountType"),
                    "customer_id": ((item.get("CustomerRef") or {}).get("value")),
                    "customer_name": ((item.get("CustomerRef") or {}).get("name")),
                    "txn_date": item.get("TxnDate"),
                    "due_date": item.get("DueDate"),
                    "doc_number": item.get("DocNumber"),
                    "name": item.get("Name") or item.get("FullyQualifiedName"),
                    "account_type": item.get("AccountType"),
                    "currency": ((item.get("CurrencyRef") or {}).get("value")) or "USD",
                }
                records.append({
                    "record_type": record_type,
                    "external_id": str(item.get("Id")),
                    "payload": payload,
                })
            if len(rows) < PAGE_SIZE:
                break
            start += PAGE_SIZE

    report = request_json(
        "GET",
        f"{QBO_BASE}/{realm_id}/reports/ProfitAndLoss?minorversion=65",
        headers=_headers(token),
    )
    income = 0.0
    expenses = 0.0
    cogs = 0.0
    for row in ((report.get("Rows") or {}).get("Row") or []):
        header = ((row.get("Header") or {}).get("ColData") or [{}])
        label = (header[0].get("value") if header else "") or row.get("group") or ""
        summary = ((row.get("Summary") or {}).get("ColData") or [{}, {}])
        value = _amount(summary[-1].get("value") if summary else 0)
        lowered = str(label).lower()
        if "income" in lowered or "revenue" in lowered:
            income += value
        elif "cogs" in lowered or "cost of goods" in lowered:
            cogs += value
        elif "expense" in lowered:
            expenses += value
    records.append({
        "record_type": "pnl",
        "external_id": f"pnl:{realm_id}",
        "payload": {
            "revenue": income,
            "cogs": cogs,
            "expenses": expenses,
            "amount": income,
            "source": "quickbooks.profit_and_loss",
        },
    })
    return records, {"start_position": 1, "provider": "quickbooks", "realm_id": realm_id}
