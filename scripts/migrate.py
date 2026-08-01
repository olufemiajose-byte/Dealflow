#!/usr/bin/env python3
"""Apply migrations in order. One command: python scripts/migrate.py

Reads DATABASE_URL from the environment (or .env in the repo root).
Tracks applied files in schema_migrations and applies each file once,
inside a transaction.
"""
import os
import sys
import pathlib

import psycopg

ROOT = pathlib.Path(__file__).resolve().parent.parent
MIGRATIONS = ROOT / "migrations"


def load_env() -> None:
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())


def main() -> int:
    load_env()
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set. Set it in the environment or .env.", file=sys.stderr)
        return 1
    files = sorted(p for p in MIGRATIONS.glob("*.sql"))
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(
            "create table if not exists schema_migrations (filename text primary key, applied_at timestamptz not null default now())"
        )
        applied = {r[0] for r in conn.execute("select filename from schema_migrations").fetchall()}
        for f in files:
            if f.name in applied:
                print(f"skip    {f.name}")
                continue
            print(f"apply   {f.name}")
            with conn.transaction():
                conn.execute(f.read_text())
                conn.execute("insert into schema_migrations (filename) values (%s)", (f.name,))
    print("migrations complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
