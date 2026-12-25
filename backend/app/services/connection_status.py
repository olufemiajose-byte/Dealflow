"""Derive connection status from stored org credentials, never host-env overwrite."""
from __future__ import annotations

from ..db import execute, q, q1
from .connector_catalog import CATALOG
from .crypto import decrypt_secret
from .providers.capabilities import provider_capability

INTERNAL_LIVE_BLOCKLIST = {"dealflow_pipeline", "knowledge"}
CSV_PREFIX = "csv_"
EXTERNAL_LIVE_PROVIDERS = {item["provider"] for item in CATALOG}


def refresh_connection_status(org_id: str) -> list[dict]:
    """Keep authorized connections connected. Never flip a stored credential to not_connected."""
    from .connector_engine import ensure_catalog

    ensure_catalog(org_id)
    creds = {
        row["provider"]: row
        for row in q(
            "select provider, credential_kind, expires_at from connection_credentials where org_id = %s",
            (org_id,),
        )
    }
    counts = {
        row["provider"]: int(row["n"])
        for row in q(
            "select provider, count(*) as n from source_records where org_id = %s group by provider",
            (org_id,),
        )
    }
    for item in CATALOG:
        provider = item["provider"]
        cred = creds.get(provider)
        synced = counts.get(provider, 0)
        if cred:
            health = "healthy"
            error = None
            expires = cred.get("expires_at")
            if expires is not None:
                from datetime import datetime, timezone
                exp = expires if getattr(expires, "tzinfo", None) else expires.replace(tzinfo=timezone.utc) if hasattr(expires, "replace") else None
                if exp and exp < datetime.now(timezone.utc):
                    health = "degraded"
                    error = "Access token expired. Refresh is required."
            execute(
                """
                update connections
                set status = 'connected',
                    data_mode = 'live',
                    health = %s,
                    last_error = %s,
                    synced_record_count = %s
                where org_id = %s and provider = %s
                """,
                (health, error, synced, org_id, provider),
            )
        else:
            current = q1(
                "select status from connections where org_id = %s and provider = %s",
                (org_id, provider),
            )
            if current and current["status"] == "connected":
                execute(
                    """
                    update connections
                    set status = 'not_connected', data_mode = 'none', health = 'unknown',
                        last_error = 'No stored credential for this workspace.'
                    where org_id = %s and provider = %s
                    """,
                    (org_id, provider),
                )
    return q("select * from connections where org_id = %s order by category, display_name", (org_id,))


def workspace_data_mode(org_id: str) -> str:
    demo = q1(
        "select email from users where org_id = %s and email like %s limit 1",
        (org_id, "demo%@dealflow.app"),
    )
    live = q1(
        """
        select count(*) as n from source_records
        where org_id = %s
          and provider = any(%s)
          and coalesce(provenance->>'mode', 'live') = 'live'
        """,
        (org_id, list(EXTERNAL_LIVE_PROVIDERS)),
    )
    if live and int(live["n"]) > 0:
        return "sample" if demo else "live"
    csv = q1(
        """
        select count(*) as n from source_records
        where org_id = %s and (provider like %s or coalesce(provenance->>'source', '') = 'csv_import')
        """,
        (org_id, f"{CSV_PREFIX}%"),
    )
    if csv and int(csv["n"]) > 0:
        return "sample" if demo else "csv"
    if demo:
        return "sample"
    return "none"


def connection_capability_report(org_id: str) -> list[dict]:
    rows = q("select provider, status, data_mode, synced_record_count, last_synced_at from connections where org_id = %s", (org_id,))
    out = []
    for row in rows:
        cap = provider_capability(row["provider"])
        synced = int(row.get("synced_record_count") or 0)
        claimed = synced > 0 and cap["sync_mode"] != "none"
        out.append({
            **dict(row),
            **cap,
            "records_synced": claimed,
            "honest_sync_note": (
                f"{synced} records stored from a real sync."
                if claimed else
                "No records have been synced from this provider."
            ),
        })
    return out


def decrypt_connection_secret(token: str | None) -> str | None:
    if not token:
        return None
    return decrypt_secret(token)
