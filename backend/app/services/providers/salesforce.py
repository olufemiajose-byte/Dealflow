"""Salesforce REST SOQL: accounts, contacts, opportunities, and stages."""
from __future__ import annotations

from fastapi import HTTPException

from .common import as_float, bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

QUERIES = (
    ("account", "SELECT Id, Name, Industry, AnnualRevenue, LastModifiedDate FROM Account"),
    ("contact", "SELECT Id, FirstName, LastName, Email, Phone, AccountId, LastModifiedDate FROM Contact"),
    ("opportunity", "SELECT Id, Name, Amount, StageName, CloseDate, Probability, LastModifiedDate, IsClosed, IsWon FROM Opportunity"),
    ("stage", "SELECT Id, MasterLabel, ApiName, SortOrder, IsClosed, IsWon FROM OpportunityStage"),
)


def _soql(instance: str, token: str, statement: str) -> list[dict]:
    url = f"{instance.rstrip('/')}/services/data/v59.0/query"
    body = request_json("GET", url, headers=bearer(token), params={"q": statement})
    rows = list(body.get("records") or [])
    pages = 1
    while not body.get("done") and body.get("nextRecordsUrl") and pages < MAX_PAGES:
        nxt = body["nextRecordsUrl"]
        if nxt.startswith("/"):
            nxt = instance.rstrip("/") + nxt
        body = request_json("GET", nxt, headers=bearer(token))
        rows.extend(body.get("records") or [])
        pages += 1
    return rows


def fetch_salesforce_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    instance = creds.get("instance_url") or creds.get("instanceUrl")
    if not token:
        return [], cursor or {}
    if not instance:
        raise HTTPException(409, "Salesforce instance_url is missing from the stored OAuth payload.")
    records: list[dict] = []
    max_modified = (cursor or {}).get("since")
    for record_type, statement in QUERIES:
        for item in _soql(instance, token, statement):
            payload = {k: v for k, v in item.items() if k != "attributes"}
            if record_type == "opportunity":
                payload["amount"] = as_float(item.get("Amount"))
                payload["stage"] = item.get("StageName")
                payload["close_date"] = item.get("CloseDate")
                payload["name"] = item.get("Name")
            if record_type == "contact":
                payload["email"] = item.get("Email")
                payload["first_name"] = item.get("FirstName")
                payload["last_name"] = item.get("LastName")
            modified = item.get("LastModifiedDate")
            if modified:
                max_modified = max(str(max_modified or ""), str(modified))
            records.append(record(record_type, item.get("Id"), payload))
    return records, next_cursor("salesforce", cursor, since=max_modified, instance_url=instance)
