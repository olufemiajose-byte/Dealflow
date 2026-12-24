"""Append-only audit trail for decisions, approvals, and executions."""
from ..db import execute, jsonb


def record(org_id: str | None, actor_id: str | None, event_type: str, payload: dict | None = None) -> None:
    execute(
        "insert into audit_events (org_id, actor_id, event_type, payload) values (%s, %s, %s, %s)",
        (org_id, actor_id, event_type, jsonb(payload or {})),
    )
