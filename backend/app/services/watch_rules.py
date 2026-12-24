"""Per-role watch rules, evaluated nightly. Rules fire watch_rule_events;
the daily briefing turns unresolved events into items with one-click actions.
Rule definitions live in role_configs.json under each role.
"""
from ..db import q, q1, execute
from ..role_config import watch_rules_for


def _fire(org_id: str, rule_key: str, deal_id: str | None = None, contact_id: str | None = None) -> bool:
    dupe = q1(
        """
        select id from watch_rule_events
        where org_id = %s and rule_key = %s and resolved_at is null
          and deal_id is not distinct from %s and contact_id is not distinct from %s
        """,
        (org_id, rule_key, deal_id, contact_id),
    )
    if dupe:
        return False
    execute(
        "insert into watch_rule_events (org_id, rule_key, deal_id, contact_id) values (%s, %s, %s, %s)",
        (org_id, rule_key, deal_id, contact_id),
    )
    return True


def evaluate_org(org_id: str) -> int:
    profile = q1("select role_key, exit_strategy from profiles where org_id = %s and completed_at is not null limit 1", (org_id,))
    role_key = profile["role_key"] if profile else "established_operator"
    fired = 0
    for rule in watch_rules_for(role_key):
        key = rule["key"]
        params = rule.get("params", {})
        if key == "stalled_deals":
            rows = q(
                """
                select id from deals where org_id = %s and status = 'active'
                  and stage not in ('closed_won','closed_lost','filtered_out')
                  and updated_at < now() - make_interval(days => %s)
                """,
                (org_id, int(params.get("days", 7))),
            )
            for r in rows:
                fired += _fire(org_id, key, deal_id=r["id"])
        elif key == "contract_expiring":
            rows = q(
                """
                select id from deals where org_id = %s and status = 'active'
                  and stage in ('contract','due_diligence')
                  and next_action_due is not null
                  and next_action_due <= current_date + make_interval(days => %s)::interval
                """,
                (org_id, int(params.get("days", 10))),
            )
            for r in rows:
                fired += _fire(org_id, key, deal_id=r["id"])
        elif key == "listing_price_review":
            rows = q(
                """
                select d.id from deals d where d.org_id = %s and d.status = 'active'
                  and d.stage = 'disposition'
                  and not exists (
                    select 1 from activities a where a.deal_id = d.id
                      and a.created_at > now() - make_interval(days => %s)
                  )
                """,
                (org_id, int(params.get("days", 21))),
            )
            for r in rows:
                fired += _fire(org_id, key, deal_id=r["id"])
        elif key == "contact_gap":
            rows = q(
                """
                select id from contacts where org_id = %s and contact_type = %s
                  and (last_contacted_at is null or last_contacted_at < now() - make_interval(days => %s))
                  and created_at < now() - make_interval(days => %s)
                """,
                (org_id, params.get("contact_type", "client"), int(params.get("days", 30)), int(params.get("days", 30))),
            )
            for r in rows:
                fired += _fire(org_id, key, contact_id=r["id"])
        elif key == "offer_cadence":
            days = int(params.get("days", 8))
            recent = q1(
                """
                select 1 as hit from deals where org_id = %s
                  and stage in ('offer','negotiation') and updated_at > now() - make_interval(days => %s)
                union
                select 1 from activities where org_id = %s and type = 'stage_change'
                  and summary like '%%to offer%%' and created_at > now() - make_interval(days => %s)
                limit 1
                """,
                (org_id, days, org_id, days),
            )
            if not recent:
                fired += _fire(org_id, key)
        elif key == "slow_market_flag":
            max_dom = int(params.get("max_dom", 180))
            rows = q(
                """
                select d.id from deals d
                join properties p on p.id = d.property_id
                where d.org_id = %s and d.status = 'active'
                  and (p.datatree_payload->>'days_on_market_county_median')::int > %s
                """,
                (org_id, max_dom),
            )
            for r in rows:
                fired += _fire(org_id, key, deal_id=r["id"])
        elif key == "appreciation_exit_flag":
            if profile and "appreciation" in (profile.get("exit_strategy") or "").lower():
                fired += _fire(org_id, key)
    return fired


def unresolved(org_id: str) -> list[dict]:
    return q(
        """
        select w.*, d.title as deal_title,
               c.first_name || ' ' || c.last_name as contact_name, c.contact_type
        from watch_rule_events w
        left join deals d on d.id = w.deal_id
        left join contacts c on c.id = w.contact_id
        where w.org_id = %s and w.resolved_at is null
        order by w.fired_at desc limit 100
        """,
        (org_id,),
    )


def resolve(org_id: str, event_id: str) -> None:
    execute(
        "update watch_rule_events set resolved_at = now() where id = %s and org_id = %s",
        (event_id, org_id),
    )
