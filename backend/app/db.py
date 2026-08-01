"""Database access. A single connection pool, dict rows, small helpers.

The service connection owns the tables and additionally scopes every query by
org_id in application code. RLS policies bind on non-owner roles (PostgREST)
and are proven by backend/tests/test_rls_cross_tenant.py.
"""
import json
from typing import Any, Optional

from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row
from psycopg.types.json import Json

from .config import get_settings

_pool: Optional[ConnectionPool] = None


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


def q(sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
    """Run a query, return all rows as dicts."""
    with pool().connection() as conn:
        cur = conn.execute(sql, params)
        if cur.description is None:
            return []
        return cur.fetchall()


def q1(sql: str, params: tuple | list = ()) -> Optional[dict[str, Any]]:
    rows = q(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: tuple | list = ()) -> int:
    with pool().connection() as conn:
        cur = conn.execute(sql, params)
        return cur.rowcount


def jsonb(value: Any) -> Json:
    """Wrap a Python value for a jsonb parameter."""
    return Json(value)


def insert_row(table: str, data: dict[str, Any]) -> dict[str, Any]:
    cols = list(data.keys())
    placeholders = ", ".join(["%s"] * len(cols))
    collist = ", ".join(cols)
    vals = [Json(v) if isinstance(v, (dict, list)) else v for v in data.values()]
    return q1(f"insert into {table} ({collist}) values ({placeholders}) returning *", vals)


def update_row(table: str, row_id: str, org_id: str, data: dict[str, Any]) -> Optional[dict[str, Any]]:
    if not data:
        return q1(f"select * from {table} where id = %s and org_id = %s", (row_id, org_id))
    sets = ", ".join(f"{k} = %s" for k in data.keys())
    vals = [Json(v) if isinstance(v, (dict, list)) else v for v in data.values()]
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
