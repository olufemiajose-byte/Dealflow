"""The daily briefing. The AI COO's opening move every morning.

Generated on first login each day and by the nightly job, stored in briefings,
opening with the exact greeting. Priority order is fixed:

  1. Stalled opportunities
  2. Defects (heartbeat violations)
  3. Due and overdue tasks
  4. Relationship gaps (role watch rules)
  5. Momentum and drops
  6. Buy box matches
  7. Idle capital
  8. One proactive recommendation tied to goal and bottleneck

Every item links to its record and ends in a one-click suggested action.
Items are computed from live data. The optional AI pass phrases the
recommendation; it never invents items.
"""
import re
import uuid
from datetime import date

from ..db import q, q1, execute, jsonb
from ..role_config import get_role
from .anthropic_client import complete, ai_available
from .kpi import latest_two, month_ago, snapshot_org
from .knowledge import context_block


def _item(kind: str, headline: str, detail: str = "", deal_id=None, contact_id=None, action=None) -> dict:
    return {
        "id": str(uuid.uuid4())[:8],
        "kind": kind,
        "headline": headline,
        "detail": detail,
        "deal_id": str(deal_id) if deal_id else None,
        "contact_id": str(contact_id) if contact_id else None,
        "action": action,
    }


_NUM_WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight", 9: "Nine"}


def _count_word(n: int) -> str:
    return _NUM_WORDS.get(n, str(n))


def _parse_capital(capital_range: str | None) -> float | None:
    if not capital_range:
        return None
    nums = re.findall(r"[\d.]+", capital_range.replace(",", ""))
    if not nums:
        return None
    value = float(nums[-1])
    lowered = capital_range.lower()
    if "m" in lowered or "million" in lowered:
        value *= 1_000_000
    elif "k" in lowered:
        value *= 1_000
    return value


def build_briefing(org_id: str, user_id: str) -> dict:
    user = q1("select * from users where id = %s", (user_id,))
    profile = q1("select * from profiles where org_id = %s and user_id = %s", (org_id, user_id)) or {}
    role_key = profile.get("role_key") or "land_investor"
    role = get_role(role_key)
    vocab = role.get("vocabulary", {})
    opp_word = vocab.get("opportunity", "opportunity")
    first_name = (user["full_name"] or user["email"]).split()[0]

    items: list[dict] = []

    # 1. Stalled opportunities.
    stalled = q(
        """
        select d.id, d.title, d.stage, c.first_name as contact_first
        from deals d left join contacts c on c.id = d.primary_contact_id
        where d.org_id = %s and d.status = 'active'
          and d.stage not in ('closed_won','closed_lost','filtered_out')
          and d.updated_at < now() - interval '7 days'
        order by d.score desc limit 10
        """,
        (org_id,),
    )
    if stalled:
        n = len(stalled)
        items.append(_item(
            "stalled",
            f"{_count_word(n)} {opp_word}{'s have' if n > 1 else ' has'} not moved in seven days.",
            "Oldest first: " + ", ".join(d["title"] for d in stalled[:3]) + ". A follow-up draft is queued on each.",
            deal_id=stalled[0]["id"],
            action={"type": "create_task", "label": "Add follow-up task for the oldest",
                    "payload": {"deal_id": str(stalled[0]["id"]), "title": f"Follow up: {stalled[0]['title']}", "due_in_days": 0}},
        ))

    # 2. Defects. The heartbeat is enforced, not suggested.
    defects = q(
        """
        select id, title from deals
        where org_id = %s and status = 'active'
          and stage not in ('closed_won','closed_lost','filtered_out')
          and (next_action is null or next_action = '' or next_action_due is null or next_action_due < current_date)
        limit 10
        """,
        (org_id,),
    )
    if defects:
        n = len(defects)
        items.append(_item(
            "defect",
            f"{_count_word(n)} deal{'s are' if n > 1 else ' is'} missing a current next action.",
            "Every deal carries a score, an owner, a probability, and a next action with a due date. These have drifted: "
            + ", ".join(d["title"] for d in defects[:3]) + ".",
            deal_id=defects[0]["id"],
            action={"type": "set_next_action", "label": "Set next action now",
                    "payload": {"deal_id": str(defects[0]["id"])}},
        ))

    # 3. Due and overdue tasks.
    due = q(
        """
        select t.id, t.title, t.due_date, t.deal_id from tasks t
        where t.org_id = %s and not t.done and t.due_date <= current_date
        order by t.due_date limit 10
        """,
        (org_id,),
    )
    if due:
        n = len(due)
        overdue = [t for t in due if t["due_date"] < date.today()]
        items.append(_item(
            "tasks",
            f"{_count_word(n)} task{'s are' if n > 1 else ' is'} due today{f', {len(overdue)} overdue' if overdue else ''}.",
            "Top of the list: " + ", ".join(t["title"] for t in due[:3]) + ".",
            deal_id=due[0]["deal_id"],
            action={"type": "complete_task", "label": f"Mark done: {due[0]['title'][:40]}",
                    "payload": {"task_id": str(due[0]["id"])}},
        ))

    # 4. Relationship gaps, from role watch rules.
    gaps = q(
        """
        select w.id, w.rule_key, w.contact_id, w.deal_id,
               c.first_name || ' ' || c.last_name as contact_name, c.contact_type,
               d.title as deal_title
        from watch_rule_events w
        left join contacts c on c.id = w.contact_id
        left join deals d on d.id = w.deal_id
        where w.org_id = %s and w.resolved_at is null
          and w.rule_key in ('contact_gap','listing_price_review','contract_expiring','suggest_filter_out','slow_market_flag')
        order by w.fired_at desc limit 12
        """,
        (org_id,),
    )
    contact_gaps = [g for g in gaps if g["rule_key"] == "contact_gap"]
    if contact_gaps:
        n = len(contact_gaps)
        ctype = contact_gaps[0].get("contact_type") or "contact"
        items.append(_item(
            "relationship",
            f"You have not contacted {_count_word(n).lower()} {ctype}{'s' if n > 1 else ''} in over 30 days.",
            ", ".join((g["contact_name"] or "Unnamed") for g in contact_gaps[:4]) + ". Relationships are pipeline.",
            contact_id=contact_gaps[0]["contact_id"],
            action={"type": "create_task", "label": f"Reach out to {contact_gaps[0]['contact_name'] or 'them'} today",
                    "payload": {"title": f"Reconnect with {contact_gaps[0]['contact_name'] or 'contact'}", "due_in_days": 0}},
        ))
    for g in gaps:
        if g["rule_key"] == "contract_expiring":
            items.append(_item(
                "watch", f"A contract window is closing on {g['deal_title']}.",
                "Expiration inside ten days. Extend it or drive it to close.",
                deal_id=g["deal_id"],
                action={"type": "view_deal", "label": "Open the deal", "payload": {"deal_id": str(g["deal_id"])}},
            ))
            break
    for g in gaps:
        if g["rule_key"] == "listing_price_review":
            items.append(_item(
                "watch", f"{g['deal_title']} has sat 21 days without a price review.",
                "Stale listings cost sellers and reputation. Review the price today.",
                deal_id=g["deal_id"],
                action={"type": "create_task", "label": "Schedule price review",
                        "payload": {"deal_id": str(g["deal_id"]), "title": "Price review with seller", "due_in_days": 1}},
            ))
            break
    for g in gaps:
        if g["rule_key"] == "suggest_filter_out":
            items.append(_item(
                "watch", f"No reply after three attempts on {g['deal_title']}.",
                "The line must keep moving. Filter it out or make one final attempt.",
                deal_id=g["deal_id"],
                action={"type": "move_stage", "label": "Move to filtered out",
                        "payload": {"deal_id": str(g["deal_id"]), "stage": "filtered_out", "event_id": str(g["id"])}},
            ))
            break

    # 5. Momentum since yesterday, and drops against last month.
    today_m, yesterday_m = latest_two(org_id)
    month_m = month_ago(org_id)
    if today_m is None:
        today_m = snapshot_org(org_id)
    if yesterday_m:
        moved = q1(
            "select count(*) as n from activities where org_id = %s and type = 'stage_change' and created_at > now() - interval '1 day'",
            (org_id,),
        )["n"]
        new_1d = today_m.get("new_opportunities_1d", 0)
        if moved or new_1d:
            items.append(_item(
                "momentum",
                f"Since yesterday: {new_1d} new {opp_word}{'s' if new_1d != 1 else ''}, {moved} stage move{'s' if moved != 1 else ''}.",
                f"Pipeline value stands at ${today_m.get('pipeline_value', 0):,.0f}.",
            ))
    if month_m:
        prev_buyers = month_m.get("buyer_pipeline") or 0
        cur_buyers = today_m.get("buyer_pipeline") or 0
        if prev_buyers >= 5 and cur_buyers < prev_buyers:
            drop = round((prev_buyers - cur_buyers) / prev_buyers * 100)
            if drop >= 10:
                items.append(_item(
                    "drop", f"Your buyer pipeline dropped {drop} percent this month.",
                    f"From {prev_buyers} to {cur_buyers} buyers. Rebuild the list before you need it.",
                    action={"type": "create_task", "label": "Block an hour for buyer outreach",
                            "payload": {"title": "Buyer list rebuild session", "due_in_days": 1}},
                ))
        prev_mkt = sum((month_m.get("marketing_volume_7d") or {}).values())
        cur_mkt = sum((today_m.get("marketing_volume_7d") or {}).values())
        if prev_mkt >= 10 and cur_mkt < prev_mkt * 0.7:
            items.append(_item(
                "drop", "Your marketing volume dropped this week.",
                f"Outreach activity fell from {prev_mkt} to {cur_mkt} touches. Opportunities entering the system is the first law of deal flow.",
                action={"type": "create_task", "label": "Schedule a campaign send",
                        "payload": {"title": "Queue next marketing campaign", "due_in_days": 1}},
            ))

    # 6. Buy box matches on new property records.
    buy_box = profile.get("buy_box") or {}
    if buy_box:
        conditions = ["org_id = %s", "created_at > now() - interval '7 days'"]
        params: list = [org_id]
        if buy_box.get("counties"):
            conditions.append("lower(county) = any(%s)")
            params.append([c.lower() for c in buy_box["counties"]])
        if buy_box.get("min_acreage"):
            conditions.append("acreage >= %s")
            params.append(buy_box["min_acreage"])
        if buy_box.get("max_price"):
            conditions.append("(assessed_value is null or assessed_value <= %s)")
            params.append(buy_box["max_price"])
        matches = q(
            f"select id, address, county, acreage from properties where {' and '.join(conditions)} "
            "and id not in (select property_id from deals where org_id = %s and property_id is not null) limit 5",
            params + [org_id],
        )
        if matches:
            m = matches[0]
            items.append(_item(
                "match",
                f"{_count_word(len(matches))} new propert{'ies match' if len(matches) > 1 else 'y matches'} your acquisition criteria.",
                f"{m['address'] or 'Unaddressed parcel'}, {m['county']} County, {m['acreage'] or '?'} acres. Inside your buy box.",
                action={"type": "add_to_pipeline", "label": "Add to pipeline",
                        "payload": {"property_id": str(m["id"]), "title": f"{m['address'] or m['county'] + ' parcel'}"}},
            ))

    # 7. Idle capital, for roles that track capital.
    if role.get("capital_tracking"):
        capital = _parse_capital(profile.get("capital_range"))
        if capital:
            deployed = float(today_m.get("capital_deployed") or 0)
            idle = capital - deployed
            if idle > capital * 0.4:
                candidates = q(
                    """
                    select id, title, score from deals where org_id = %s and status = 'active'
                      and stage in ('qualification','analysis','offer','negotiation')
                    order by score desc, probability desc limit 3
                    """,
                    (org_id,),
                )
                if candidates:
                    names = ", ".join(c["title"] for c in candidates)
                    items.append(_item(
                        "capital",
                        f"You have ${idle:,.0f} sitting idle.",
                        f"Based on your goals, here are {_count_word(len(candidates)).lower()} opportunities in your pipeline worth advancing: {names}.",
                        deal_id=candidates[0]["id"],
                        action={"type": "view_deal", "label": f"Advance {candidates[0]['title'][:36]}",
                                "payload": {"deal_id": str(candidates[0]["id"])}},
                    ))

    # 8. One proactive recommendation tied to the stated goal and bottleneck.
    items.append(_recommendation(org_id, user_id, profile, role, items))

    greeting = f"Good morning, {first_name}. Here is what needs your attention today."
    body = {
        "greeting": greeting,
        "date": str(date.today()),
        "role_key": role_key,
        "items": items,
    }
    execute(
        """
        insert into briefings (org_id, user_id, briefing_date, body) values (%s, %s, %s, %s)
        on conflict (org_id, user_id, briefing_date) do update set body = excluded.body
        """,
        (org_id, user_id, date.today(), jsonb(body)),
    )
    return body


def _recommendation(org_id: str, user_id: str, profile: dict, role: dict, items: list[dict]) -> dict:
    goal = ""
    goals = profile.get("goals") or {}
    if isinstance(goals, dict):
        goal = goals.get("twelve_month") or goals.get("summary") or ""
    bottleneck = profile.get("bottleneck") or ""

    offer_gap = q1(
        "select id from watch_rule_events where org_id = %s and rule_key = 'offer_cadence' and resolved_at is null limit 1",
        (org_id,),
    )
    if offer_gap:
        days = next((r.get("params", {}).get("days", 8) for r in role.get("watch_rules", []) if r["key"] == "offer_cadence"), 8)
        return _item(
            "recommendation",
            f"You have not submitted an offer in {days} days.",
            "Offers are the only lever that closes deals. Pick the highest score in qualification and put a number on it today.",
            action={"type": "create_task", "label": "Task: submit one offer today", "payload": {"title": "Submit one offer today", "due_in_days": 0}},
        )

    fallback_detail = (
        f"Your stated bottleneck is {bottleneck.lower().rstrip('.')}. " if bottleneck else ""
    ) + (
        f"The goal on file: {goal.rstrip('.')}. " if goal else ""
    ) + "Move one deal one stage today. Consistency compounds."
    rec = _item(
        "recommendation",
        "One thing that moves the needle today.",
        fallback_detail,
        action={"type": "create_task", "label": "Make it a task", "payload": {"title": "Move one deal one stage", "due_in_days": 0}},
    )

    if ai_available():
        knowledge = context_block(org_id, f"{goal} {bottleneck}", 4)
        summary = [{"kind": i["kind"], "headline": i["headline"]} for i in items]
        result = complete(
            org_id, user_id,
            system=(
                "You are the AI COO inside DealFlow. Write ONE proactive recommendation for today, "
                "tied to the user's stated 12-month goal and current bottleneck. Two sentences maximum. "
                "Calm operator register. No hype, no em dashes, no en dashes. "
                f"User goal: {goal or 'not stated'}. Bottleneck: {bottleneck or 'not stated'}. "
                f"Account knowledge:\n{knowledge}"
            ),
            messages=[{"role": "user", "content": f"Today's briefing items so far: {summary}. What is the one recommendation?"}],
            tier="reasoning",
            max_tokens=300,
        )
        if result["text"]:
            rec["detail"] = result["text"]
    return rec


def get_or_build_today(org_id: str, user_id: str) -> dict:
    row = q1(
        "select body from briefings where org_id = %s and user_id = %s and briefing_date = current_date",
        (org_id, user_id),
    )
    if row:
        return row["body"]
    return build_briefing(org_id, user_id)
