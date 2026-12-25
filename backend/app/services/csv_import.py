"""CSV and business snapshot import into source_records with idempotency."""
from __future__ import annotations

import csv
import hashlib
import io

from fastapi import HTTPException

from ..db import jsonb, q1
from .audit import record
from .metrics import recompute_metrics

KIND_MAP = {
    "stripe": "charge",
    "invoice": "invoice",
    "crm": "opportunity",
    "ads": "ad_spend",
    "pnl": "pnl",
    "funnel": "application",
    "snapshot": "snapshot",
}


def _kind_from_headers(headers: list[str], declared: str | None) -> str:
    if declared and declared in KIND_MAP:
        return declared
    lowered = {h.lower() for h in headers}
    if "object_type" in lowered or "invoice_id" in lowered or "invoice" in lowered:
        return "invoice"
    if {"amount", "status"} <= lowered or "charge_id" in lowered:
        return "stripe"
    if {"spend", "campaign"} & lowered:
        return "ads"
    if {"revenue", "cogs"} <= lowered or "gross_profit" in lowered:
        return "pnl"
    if {"stage", "deal", "opportunity"} & lowered:
        return "crm"
    if "applications" in lowered or "period" in lowered:
        return "funnel"
    return "snapshot"


def import_csv(org_id: str, user_id: str, filename: str, content: str, kind: str | None = None) -> dict:
    if not content.strip():
        raise HTTPException(422, "CSV content is empty.")
    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        raise HTTPException(422, "CSV is missing a header row.")
    resolved = _kind_from_headers(list(reader.fieldnames), kind)
    record_type = KIND_MAP[resolved]
    inserted = 0
    duplicates = 0
    rows = 0
    for raw in reader:
        rows += 1
        payload = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in raw.items() if k}
        for numeric in ("amount", "spend", "revenue", "cogs", "collected", "applications", "ctr"):
            if payload.get(numeric) not in (None, ""):
                try:
                    payload[numeric] = float(str(payload[numeric]).replace("$", "").replace(",", ""))
                except ValueError:
                    pass
        row_kind = resolved
        object_type = str(payload.get("object_type") or payload.get("record_type") or "").lower()
        if object_type in {"invoice", "invoices"}:
            row_kind = "invoice"
        elif object_type in {"charge", "payment", "refund"}:
            row_kind = "stripe"
        record_type = KIND_MAP[row_kind]
        external = (
            payload.get("id") or payload.get("charge_id") or payload.get("invoice_id")
            or payload.get("external_id") or payload.get("deal_id")
            or payload.get("campaign") or hashlib.sha256(str(sorted(payload.items())).encode()).hexdigest()[:16]
        )
        key = f"csv:{row_kind}:{external}"
        existing = q1("select id from source_records where org_id = %s and idempotency_key = %s", (org_id, key))
        if existing:
            duplicates += 1
            continue
        q1(
            """
            insert into source_records (org_id, provider, record_type, external_id, idempotency_key, payload, provenance)
            values (%s, %s, %s, %s, %s, %s, %s) returning id
            """,
            (
                org_id, f"csv_{row_kind}", record_type, str(external), key, jsonb(payload),
                jsonb({"filename": filename, "kind": row_kind, "source": "csv_import"}),
            ),
        )
        inserted += 1
    metrics = recompute_metrics(org_id)
    row = q1(
        """
        insert into csv_imports (org_id, user_id, filename, kind, row_count, inserted_count, duplicate_count)
        values (%s, %s, %s, %s, %s, %s, %s) returning *
        """,
        (org_id, user_id, filename, resolved, rows, inserted, duplicates),
    )
    record(org_id, user_id, "csv.imported", {"filename": filename, "inserted": inserted, "duplicates": duplicates})
    return {
        "import": row,
        "kind": resolved,
        "row_count": rows,
        "inserted": inserted,
        "duplicates": duplicates,
        "metrics": metrics,
    }
