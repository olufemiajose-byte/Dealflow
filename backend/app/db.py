"""Database access. A single connection pool, dict rows, small helpers.

Every query runs as the non-owner role `dealflow_app` so Postgres RLS is
enforced at the database layer. Request traffic sets `app.org_id`. Login,
webhooks, and workers set `app.system` because they already scope by org_id
in application SQL.
"""
from __future__ import annotations

import contextvars
import json
from typing import Any, Optional

from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row
from psycopg.types.json import Json

from .config import get_settings

_pool: Optional[ConnectionPool] = None
_org_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("dealflow_org_id", default=None)
_system: contextvars.ContextVar[bool] = contextvars.ContextVar("dealflow_system", default=True)


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            get_settings().database_url,
            min_size=1,
            max_size=10,
            kwargs={"row_factory": dict_row},
            open=True,
        )
    return _pool


def set_request_org(org_id: str | None) -> None:
    _org_id.set(str(org_id) if org_id else None)
    _system.set(org_id is None)


def clear_request_org() -> None:
    _org_id.set(None)
    _system.set(True)


def apply_rls(conn, org_id: str | None = None, system: bool | None = None) -> None:
    """Become the restricted role and bind the tenant for this transaction."""
    try:
        conn.execute("SET LOCAL ROLE dealflow_app")
    except Exception as exc:
        if get_settings().app_env.lower() == "production":
            raise RuntimeError(
                "Failed to assume dealflow_app role; refusing to continue as table owner"
            ) from exc
        return
    use_system = _system.get() if system is None else system
    bound = org_id if org_id is not None else _org_id.get()
    if bound and not use_system:
        conn.execute("select set_config('app.org_id', %s, true)", (str(bound),))
        conn.execute("select set_config('app.system', 'off', true)")
    else:
        conn.execute("select set_config('app.system', 'on', true)")
        if bound:
            conn.execute("select set_config('app.org_id', %s, true)", (str(bound),))


def q(sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
    """Run a query, return all rows as dicts."""
    with pool().connection() as conn:
        apply_rls(conn)
        cur = conn.execute(sql, params)
        if cur.description is None:
            return []
        return cur.fetchall()


def q1(sql: str, params: tuple | list = ()) -> Optional[dict[str, Any]]:
    rows = q(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: tuple | list = ()) -> int:
    with pool().connection() as conn:
        apply_rls(conn)
        cur = conn.execute(sql, params)
        return cur.rowcount


def _json_default(o: Any):
    import datetime
    import decimal
    if isinstance(o, decimal.Decimal):
        return float(o)
    if isinstance(o, (datetime.date, datetime.datetime)):
        return o.isoformat()
    import uuid
    if isinstance(o, uuid.UUID):
        return str(o)
    raise TypeError(f"Object of type {type(o).__name__} is not JSON serializable")


def _dumps(value: Any) -> str:
    return json.dumps(value, default=_json_default)


def jsonb(value: Any) -> Json:
    """Wrap a Python value for a jsonb parameter. Decimals, dates, and UUIDs
    from prior SQL reads serialize cleanly."""
    return Json(value, dumps=_dumps)


def insert_row(table: str, data: dict[str, Any]) -> dict[str, Any]:
    cols = list(data.keys())
    placeholders = ", ".join(["%s"] * len(cols))
    collist = ", ".join(cols)
    vals = [jsonb(v) if isinstance(v, (dict, list)) else v for v in data.values()]
    return q1(f"insert into {table} ({collist}) values ({placeholders}) returning *", vals)


def update_row(table: str, row_id: str, org_id: str, data: dict[str, Any]) -> Optional[dict[str, Any]]:
    if not data:
        return q1(f"select * from {table} where id = %s and org_id = %s", (row_id, org_id))
    sets = ", ".join(f"{k} = %s" for k in data.keys())
    vals = [jsonb(v) if isinstance(v, (dict, list)) else v for v in data.values()]
    return q1(
        f"update {table} set {sets} where id = %s and org_id = %s returning *",
        vals + [row_id, org_id],
    )


def log_activity(
    org_id: str,
    type_: str,
    summary: str,
    deal_id: str | None = None,
    contact_id: str | None = None,
    created_by: str | None = None,
) -> None:
    """Every automated or user-relevant act lands in the activity log."""
    execute(
        "insert into activities (org_id, deal_id, contact_id, type, summary, created_by) values (%s, %s, %s, %s, %s, %s)",
        (org_id, deal_id, contact_id, type_, summary, created_by),
    )
