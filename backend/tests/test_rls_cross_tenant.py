"""Cross-tenant isolation proof.

Creates two organizations, each with a user and a deal, then connects as a
non-owner role (the posture of Supabase's `authenticated` PostgREST role) and
proves that org B cannot read or write org A's rows under RLS.

Runs against DATABASE_URL (defaults to the local dev database). Skips if no
database is reachable.
"""
import os
import uuid
import json
from urllib.parse import quote, urlsplit, urlunsplit

import pytest

psycopg = pytest.importorskip("psycopg")

DB_URL = os.environ.get("DATABASE_URL", "postgresql://dealflow:dealflow@localhost:5432/dealflow")
PROBE_ROLE = "rls_probe"
PROBE_PASSWORD = "probe"


def _build_probe_url(db_url: str, role: str = PROBE_ROLE, password: str = PROBE_PASSWORD) -> str:
    parts = urlsplit(db_url)
    host = parts.hostname or "localhost"
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    port = f":{parts.port}" if parts.port else ""
    netloc = f"{quote(role, safe='')}:{quote(password, safe='')}@{host}{port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


PROBE_URL = _build_probe_url(DB_URL)


def _admin():
    try:
        return psycopg.connect(DB_URL, autocommit=True)
    except Exception:
        pytest.skip("database not reachable")


@pytest.fixture(scope="module")
def tenants():
    admin = _admin()
    ids = {}
    for org_name in ("Org A", "Org B"):
        org_id = admin.execute(
            "insert into organizations (name) values (%s) returning id", (org_name,)
        ).fetchone()[0]
        user_id = admin.execute(
            "insert into users (org_id, email, full_name) values (%s, %s, %s) returning id",
            (org_id, f"rls-{uuid.uuid4()}@test.local", org_name + " user"),
        ).fetchone()[0]
        deal_id = admin.execute(
            "insert into deals (org_id, title, owner_user_id) values (%s, %s, %s) returning id",
            (org_id, f"Secret deal of {org_name}", user_id),
        ).fetchone()[0]
        admin.execute(
            "insert into contacts (org_id, first_name, contact_type) values (%s, %s, 'seller')",
            (org_id, org_name + " contact"),
        )
        key = org_name[-1].lower()
        ids[key] = {"org": org_id, "user": user_id, "deal": deal_id}
    # A login role that is NOT the table owner, matching PostgREST's posture.
    admin.execute(
        f"""
        do $$ begin
          if exists (select 1 from pg_roles where rolname = '{PROBE_ROLE}') then
            execute 'grant {PROBE_ROLE} to current_user';
            execute 'drop owned by {PROBE_ROLE}';
            execute 'drop role {PROBE_ROLE}';
          end if;
        end $$
        """
    )
    admin.execute(f"create role {PROBE_ROLE} login password 'probe'")
    admin.execute(f"grant usage on schema public to {PROBE_ROLE}")
    admin.execute(f"grant select, insert, update, delete on all tables in schema public to {PROBE_ROLE}")
    admin.execute(f"grant execute on function public.current_org_id() to {PROBE_ROLE}")
    yield ids
    for k in ids.values():
        admin.execute("delete from organizations where id = %s", (k["org"],))
    admin.execute(f"grant {PROBE_ROLE} to current_user")
    admin.execute(f"drop owned by {PROBE_ROLE}; drop role if exists {PROBE_ROLE}")
    admin.close()


def _probe_as(user_id):
    conn = psycopg.connect(PROBE_URL, autocommit=True)
    claims = json.dumps({"sub": str(user_id), "role": "authenticated"})
    conn.execute("select set_config('request.jwt.claims', %s, false)", (claims,))
    return conn


def test_org_a_sees_only_org_a(tenants):
    with _probe_as(tenants["a"]["user"]) as conn:
        rows = conn.execute("select org_id from deals").fetchall()
        assert rows, "org A should see its own deals"
        assert all(r[0] == tenants["a"]["org"] for r in rows)
        orgs = conn.execute("select id from organizations").fetchall()
        assert [r[0] for r in orgs] == [tenants["a"]["org"]]


def test_org_b_cannot_read_org_a(tenants):
    with _probe_as(tenants["b"]["user"]) as conn:
        rows = conn.execute(
            "select * from deals where id = %s", (tenants["a"]["deal"],)
        ).fetchall()
        assert rows == []
        contacts = conn.execute(
            "select * from contacts where org_id = %s", (tenants["a"]["org"],)
        ).fetchall()
        assert contacts == []
        users = conn.execute(
            "select * from users where org_id = %s", (tenants["a"]["org"],)
        ).fetchall()
        assert users == []


def test_org_b_cannot_write_into_org_a(tenants):
    with _probe_as(tenants["b"]["user"]) as conn:
        with pytest.raises(psycopg.errors.Error):
            conn.execute(
                "insert into deals (org_id, title, owner_user_id) values (%s, 'intrusion', %s)",
                (tenants["a"]["org"], tenants["b"]["user"]),
            )
        # An update aimed across the fence must touch zero rows.
        res = conn.execute(
            "update deals set title = 'hijacked' where id = %s", (tenants["a"]["deal"],)
        )
        assert res.rowcount == 0


def test_no_claims_sees_nothing(tenants):
    conn = psycopg.connect(PROBE_URL, autocommit=True)
    with conn:
        assert conn.execute("select count(*) from deals").fetchone()[0] == 0
        assert conn.execute("select count(*) from organizations").fetchone()[0] == 0


def test_build_probe_url_preserves_host_port_and_query():
    url = _build_probe_url(
        "postgresql://staging_admin:secret123@db.example.supabase.co:6543/postgres?sslmode=require"
    )
    assert url == "postgresql://rls_probe:probe@db.example.supabase.co:6543/postgres?sslmode=require"
