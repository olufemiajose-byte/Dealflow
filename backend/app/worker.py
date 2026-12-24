"""Always-on DealFlow worker.

Runs heartbeat, overnight diagnostics, incremental sync, token refresh, and
trigger evaluation with per-org window locks and graceful shutdown.

    python -m app.worker
"""
from __future__ import annotations

import logging
import os
import signal
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .db import execute, q, q1
from .jobs.nightly import run_for_org
from .middleware import setup_logging
from .services.connection_status import refresh_connection_status
from .services.connector_engine import load_credentials, refresh_oauth, sync_connection
from .services.proactivity import ensure_settings, evaluate_triggers
from .services.routines import run_routine

log = logging.getLogger("dealflow.worker")
_STOP = False


def _handle_stop(signum, frame) -> None:  # noqa: ARG001
    global _STOP
    _STOP = True
    log.info("worker shutdown requested signal=%s", signum)


def poll_seconds() -> int:
    try:
        return max(15, int(os.environ.get("WORKER_POLL_SECONDS") or 60))
    except ValueError:
        return 60


def acquire_lock(org_id: str, window_key: str, ttl_seconds: int = 900) -> bool:
    lock_key = f"{org_id}:{window_key}"
    execute("delete from worker_locks where expires_at < now()")
    row = q1(
        """
        insert into worker_locks (lock_key, org_id, window_key, expires_at)
        values (%s, %s, %s, now() + (%s || ' seconds')::interval)
        on conflict (lock_key) do nothing
        returning lock_key
        """,
        (lock_key, org_id, window_key, str(ttl_seconds)),
    )
    return bool(row)


def _local_now(tz_name: str) -> datetime:
    try:
        tz = ZoneInfo(tz_name or "America/New_York")
    except Exception:
        tz = ZoneInfo("America/New_York")
    return datetime.now(timezone.utc).astimezone(tz)


def refresh_expiring_tokens(org_id: str) -> int:
    refreshed = 0
    rows = q(
        """
        select provider, expires_at, credential_kind
        from connection_credentials
        where org_id = %s and credential_kind = 'oauth'
        """,
        (org_id,),
    )
    now = datetime.now(timezone.utc)
    for row in rows:
        expires = row.get("expires_at")
        if not expires:
            continue
        exp = expires if getattr(expires, "tzinfo", None) else expires.replace(tzinfo=timezone.utc)
        if exp - now > timedelta(minutes=20):
            continue
        creds = load_credentials(org_id, row["provider"]) or {}
        if not creds.get("refresh_token"):
            continue
        try:
            refresh_oauth(org_id, row["provider"])
            refreshed += 1
        except Exception:
            log.exception("token refresh failed org=%s provider=%s", org_id, row["provider"])
    return refreshed


def incremental_sync(org_id: str) -> list[dict]:
    results = []
    rows = q(
        "select provider, authorized_user_id from connections where org_id = %s and status = 'connected'",
        (org_id,),
    )
    for row in rows:
        try:
            results.append(sync_connection(org_id, str(row["authorized_user_id"] or org_id), row["provider"]))
        except Exception as exc:
            results.append({"provider": row["provider"], "error": str(exc)})
    return results


def run_org_cycle(org_id: str, now: datetime | None = None) -> dict:
    settings = ensure_settings(org_id)
    local = now or _local_now(settings.get("timezone") or "America/New_York")
    hour = local.hour
    minute = local.minute
    result = {"org_id": org_id, "local_hour": hour, "actions": []}

    refresh_connection_status(org_id)
    refreshed = refresh_expiring_tokens(org_id)
    if refreshed:
        result["actions"].append({"token_refresh": refreshed})

    # Twice-daily heartbeat at 09:00 and 15:00 local time.
    if hour in {9, 15} and minute < 20:
        window = f"heartbeat:{local.date().isoformat()}:{hour}"
        if acquire_lock(org_id, window):
            heartbeat = run_routine(org_id, None, "heartbeat", force=True)
            evaluation = evaluate_triggers(org_id, None, hour=hour)
            result["actions"].append({"heartbeat": heartbeat.get("outcome"), "triggers": evaluation.get("outcome")})
        else:
            result["actions"].append({"heartbeat": "locked"})

    # Overnight deep diagnostic around 02:00 local.
    if hour == 2 and minute < 20:
        window = f"overnight:{local.date().isoformat()}"
        if acquire_lock(org_id, window, ttl_seconds=3600):
            sync = incremental_sync(org_id)
            nightly = run_for_org(org_id)
            result["actions"].append({"overnight": True, "sync": sync, "investigation_id": nightly.get("investigation_id")})
        else:
            result["actions"].append({"overnight": "locked"})

    # Event triggers run every cycle; anti-noise stays inside evaluate_triggers.
    trigger_window = f"triggers:{local.strftime('%Y-%m-%dT%H')}"
    if acquire_lock(org_id, trigger_window, ttl_seconds=3000):
        evaluation = evaluate_triggers(org_id, None, hour=hour)
        result["actions"].append({"evaluate_triggers": evaluation.get("outcome")})
    return result


def run_once() -> list[dict]:
    orgs = q("select id from organizations")
    out = []
    for org in orgs:
        try:
            out.append(run_org_cycle(str(org["id"])))
        except Exception:
            log.exception("worker cycle failed org=%s", org["id"])
    return out


def main() -> None:
    setup_logging()
    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)
    log.info("dealflow worker started poll=%ss", poll_seconds())
    while not _STOP:
        run_once()
        for _ in range(poll_seconds()):
            if _STOP:
                break
            time.sleep(1)
    log.info("dealflow worker stopped")


if __name__ == "__main__":
    main()
