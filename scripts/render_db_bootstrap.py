#!/usr/bin/env python3
"""Bootstrap DealFlow's logical database on a shared Render Postgres instance.

Render injects DATABASE_URL for the existing `olufemi-db` instance, which
points at `olufemi_db` used by other apps. This script:

1. Connects with that URL (never prints or logs it).
2. Creates a separate logical database `dealflow` if it does not exist.
3. Rewrites DATABASE_URL to that database.
4. Applies migrations/*.sql idempotently under an advisory lock.
5. Sets os.environ["DATABASE_URL"] and execs the target process.

Works whether invoked from the repo root or from backend/.
"""
from __future__ import annotations

import os
import pathlib
import re
import sys
from urllib.parse import urlsplit, urlunsplit

ROOT = pathlib.Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
MIGRATIONS = ROOT / "migrations"
DEFAULT_DB_NAME = "dealflow"
ADVISORY_LOCK_KEY = 727001
_DB_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_URL_RE = re.compile(r"postgres(?:ql)?://\S+", re.IGNORECASE)


def scrub_secrets(message: object) -> str:
    """Strip database URLs (and embedded passwords) from error text."""
    return _URL_RE.sub("[redacted-database-url]", str(message))


def dealflow_db_name() -> str:
    name = (os.environ.get("DEALFLOW_DB_NAME") or DEFAULT_DB_NAME).strip() or DEFAULT_DB_NAME
    if not _DB_NAME_RE.match(name):
        raise ValueError("DEALFLOW_DB_NAME must be a simple Postgres identifier")
    return name


def rewrite_database_url(url: str, db_name: str) -> str:
    """Return the same connection URL pointed at db_name."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, f"/{db_name}", parts.query, parts.fragment))


def prepare_runtime() -> None:
    """Make app.main, app.worker, and app.jobs.nightly importable from any cwd."""
    backend = str(BACKEND)
    os.chdir(backend)
    current = os.environ.get("PYTHONPATH", "")
    parts = [backend]
    if current:
        parts.extend(p for p in current.split(os.pathsep) if p and p != backend)
    os.environ["PYTHONPATH"] = os.pathsep.join(parts)
    if backend not in sys.path:
        sys.path.insert(0, backend)


def _connect(url: str, *, autocommit: bool = False):
    import psycopg

    return psycopg.connect(url, autocommit=autocommit)


def ensure_logical_database(admin_url: str, db_name: str) -> None:
    """Create db_name on the shared instance if it is not already present."""
    from psycopg import sql
    from psycopg.errors import DuplicateDatabase

    with _connect(admin_url, autocommit=True) as conn:
        exists = conn.execute(
            "select 1 from pg_database where datname = %s",
            (db_name,),
        ).fetchone()
        if exists:
            return
        try:
            conn.execute(sql.SQL("create database {}").format(sql.Identifier(db_name)))
        except DuplicateDatabase:
            return


def apply_migrations(conn, migrations_dir: pathlib.Path | None = None) -> list[str]:
    """Apply pending SQL files in sorted order. Returns filenames applied this run."""
    directory = migrations_dir or MIGRATIONS
    files = sorted(p for p in directory.glob("*.sql"))
    conn.execute(
        "create table if not exists schema_migrations ("
        "filename text primary key, applied_at timestamptz not null default now())"
    )
    applied = {row[0] for row in conn.execute("select filename from schema_migrations").fetchall()}
    newly_applied: list[str] = []
    for path in files:
        if path.name in applied:
            continue
        with conn.transaction():
            conn.execute(path.read_text())
            conn.execute("insert into schema_migrations (filename) values (%s)", (path.name,))
        newly_applied.append(path.name)
    return newly_applied


def bootstrap(database_url: str | None = None) -> str:
    """Create the DealFlow database, migrate it, and return the rewritten URL."""
    url = database_url if database_url is not None else os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    db_name = dealflow_db_name()
    ensure_logical_database(url, db_name)
    dealflow_url = rewrite_database_url(url, db_name)
    conn = _connect(dealflow_url, autocommit=True)
    try:
        conn.execute("select pg_advisory_lock(%s)", (ADVISORY_LOCK_KEY,))
        try:
            apply_migrations(conn)
        finally:
            conn.execute("select pg_advisory_unlock(%s)", (ADVISORY_LOCK_KEY,))
    finally:
        conn.close()
    os.environ["DATABASE_URL"] = dealflow_url
    return dealflow_url


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: render_db_bootstrap.py <command> [args...]", file=sys.stderr)
        return 2
    try:
        bootstrap()
        prepare_runtime()
    except Exception as exc:
        print(scrub_secrets(exc), file=sys.stderr)
        return 1
    os.execvp(args[0], args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
