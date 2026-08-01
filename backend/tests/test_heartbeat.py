"""The pipeline heartbeat is enforced in code, not suggested in copy.

Every deal carries a score, an owner, and a probability at the schema level,
and the defect check flags a missing or overdue next action.
"""
import os
import uuid

import pytest

psycopg = pytest.importorskip("psycopg")

DB_URL = os.environ.get("DATABASE_URL", "postgresql://dealflow:dealflow@localhost:5432/dealflow")


@pytest.fixture(scope="module")
def org():
    try:
        conn = psycopg.connect(DB_URL, autocommit=True)
    except Exception:
        pytest.skip("database not reachable")
    org_id = conn.execute("insert into organizations (name) values ('Heartbeat Test') returning id").fetchone()[0]
    user_id = conn.execute(
        "insert into users (org_id, email) values (%s, %s) returning id",
        (org_id, f"hb-{uuid.uuid4()}@test.local"),
    ).fetchone()[0]
    yield {"conn": conn, "org": org_id, "user": user_id}
    conn.execute("delete from organizations where id = %s", (org_id,))
    conn.close()


def test_owner_is_not_null(org):
    with pytest.raises(psycopg.errors.NotNullViolation):
        org["conn"].execute(
            "insert into deals (org_id, title, owner_user_id) values (%s, 'ownerless', null)",
            (org["org"],),
        )


def test_score_and_probability_default_and_bound(org):
    row = org["conn"].execute(
        "insert into deals (org_id, title, owner_user_id) values (%s, 'defaults', %s) returning score, probability",
        (org["org"], org["user"]),
    ).fetchone()
    assert row[0] == 50 and float(row[1]) == 0.5
    with pytest.raises(psycopg.errors.CheckViolation):
        org["conn"].execute(
            "insert into deals (org_id, title, owner_user_id, score) values (%s, 'bad score', %s, 140)",
            (org["org"], org["user"]),
        )
    with pytest.raises(psycopg.errors.CheckViolation):
        org["conn"].execute(
            "insert into deals (org_id, title, owner_user_id, probability) values (%s, 'bad p', %s, 1.4)",
            (org["org"], org["user"]),
        )


def test_stage_change_writes_activity(org):
    deal_id = org["conn"].execute(
        "insert into deals (org_id, title, owner_user_id) values (%s, 'mover', %s) returning id",
        (org["org"], org["user"]),
    ).fetchone()[0]
    org["conn"].execute("update deals set stage = 'offer' where id = %s", (deal_id,))
    acts = org["conn"].execute(
        "select summary from activities where deal_id = %s and type = 'stage_change'",
        (deal_id,),
    ).fetchall()
    assert acts and "opportunity" in acts[0][0] and "offer" in acts[0][0]


def test_defect_check_flags_missing_next_action(org):
    org["conn"].execute(
        "insert into deals (org_id, title, owner_user_id, next_action) values (%s, 'defective', %s, null)",
        (org["org"], org["user"]),
    )
    rows = org["conn"].execute(
        """
        select title from deals
        where org_id = %s and status = 'active'
          and stage not in ('closed_won','closed_lost','filtered_out')
          and (next_action is null or next_action = '' or next_action_due is null
               or next_action_due < current_date)
        """,
        (org["org"],),
    ).fetchall()
    assert any(r[0] == "defective" for r in rows)
