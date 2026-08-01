"""The workflow automation engine.

Nine automations, each toggleable per account. Automate the repetitive work,
keep humans in control of key decisions. Every automated act writes to the
activity log. Nothing fires silently.

Keys:
  follow_up_drafts        stalled-deal follow-up drafts queued for approval
  stage_checklists        stage transitions create that stage's checklist tasks
  document_generation     one-click contracts and letters from deal data
  transaction_checklists  role checklist document auto-attached at Contract
  reminders               next-action due dates surface in briefing and alerts
  email_drafting          AI drafts saved to the deal for copy-out
  pipeline_suggestions    rule-based movement suggestions, user confirms
  team_assignment         round-robin owner assignment on team accounts
  weekly_report           weekly summary report per account
"""
from datetime import date, timedelta

from ..db import q, q1, execute, log_activity, jsonb
from ..role_config import stage_checklist, get_role

AUTOMATION_KEYS = [
    "follow_up_drafts", "stage_checklists", "document_generation",
    "transaction_checklists", "reminders", "email_drafting",
    "pipeline_suggestions", "team_assignment", "weekly_report",
]


def is_enabled(org_id: str, key: str) -> bool:
    row = q1(
        "select enabled from automation_settings where org_id = %s and automation_key = %s",
        (org_id, key),
    )
    return row["enabled"] if row else True  # on by default


def settings_for(org_id: str) -> dict[str, bool]:
    rows = q("select automation_key, enabled from automation_settings where org_id = %s", (org_id,))
    overrides = {r["automation_key"]: r["enabled"] for r in rows}
    return {k: overrides.get(k, True) for k in AUTOMATION_KEYS}


def set_enabled(org_id: str, key: str, enabled: bool) -> None:
    execute(
        """
        insert into automation_settings (org_id, automation_key, enabled)
        values (%s, %s, %s)
        on conflict (org_id, automation_key) do update set enabled = excluded.enabled, updated_at = now()
        """,
        (org_id, key, enabled),
    )


# Stage-entry automations ------------------------------------------------------

def on_stage_entered(org_id: str, deal: dict, stage: str, actor_user_id: str) -> None:
    role_key = deal.get("role_context") or "land_investor"

    if is_enabled(org_id, "stage_checklists"):
        items = stage_checklist(role_key, stage)
        created = 0
        for title in items:
            exists = q1(
                "select id from tasks where org_id = %s and deal_id = %s and title = %s",
                (org_id, deal["id"], title),
            )
            if not exists:
                execute(
                    "insert into tasks (org_id, deal_id, title, due_date, assigned_user_id, source) values (%s, %s, %s, %s, %s, 'automation')",
                    (org_id, deal["id"], title, date.today() + timedelta(days=3), deal["owner_user_id"]),
                )
                created += 1
        if created:
            log_activity(
                org_id, "automation",
                f"Checklist for stage {stage} attached: {created} tasks created",
                deal_id=deal["id"],
            )

    if stage == "contract" and is_enabled(org_id, "transaction_checklists"):
        from .documents import attach_transaction_checklist
        attach_transaction_checklist(org_id, deal, role_key)

    # Closed outcomes feed the knowledge layer: every closed_won and
    # closed_lost writes a structured lesson record.
    if stage in ("closed_won", "closed_lost"):
        from .knowledge import write_deal_lesson
        write_deal_lesson(org_id, deal, stage)


# New-deal automations ---------------------------------------------------------

def assign_owner_round_robin(org_id: str, fallback_user_id: str) -> str:
    """Round-robin owner assignment for new opportunities on team accounts."""
    if not is_enabled(org_id, "team_assignment"):
        return fallback_user_id
    members = q("select id from users where org_id = %s order by created_at", (org_id,))
    if len(members) < 2:
        return fallback_user_id
    last = q1(
        "select owner_user_id from deals where org_id = %s order by created_at desc limit 1",
        (org_id,),
    )
    ids = [str(m["id"]) for m in members]
    if not last:
        return ids[0]
    try:
        idx = ids.index(str(last["owner_user_id"]))
        return ids[(idx + 1) % len(ids)]
    except ValueError:
        return ids[0]


# Nightly automations ----------------------------------------------------------

def queue_follow_up_drafts(org_id: str) -> int:
    """Draft a follow-up for every stalled active deal and save it to the deal
    as a document awaiting approval. No external send in this build."""
    if not is_enabled(org_id, "follow_up_drafts"):
        return 0
    stalled = q(
        """
        select d.*, c.first_name as contact_first
        from deals d
        left join contacts c on c.id = d.primary_contact_id
        where d.org_id = %s and d.status = 'active'
          and d.stage not in ('closed_won', 'closed_lost', 'filtered_out')
          and d.updated_at < now() - interval '7 days'
          and not exists (
            select 1 from documents doc
            where doc.deal_id = d.id and doc.doc_type = 'follow_up_draft'
              and doc.created_at > now() - interval '7 days'
          )
        limit 25
        """,
        (org_id,),
    )
    from .outreach import draft_follow_up
    count = 0
    for deal in stalled:
        body = draft_follow_up(org_id, deal)
        execute(
            "insert into documents (org_id, deal_id, doc_type, title, body, generated, template_key) values (%s, %s, 'follow_up_draft', %s, %s, true, 'follow_up')",
            (org_id, deal["id"], f"Follow-up draft: {deal['title']}", body),
        )
        log_activity(org_id, "automation", "Follow-up draft queued for approval", deal_id=deal["id"])
        count += 1
    return count


def suggest_pipeline_moves(org_id: str) -> int:
    """No reply after 3 outreach attempts: suggest moving to filtered_out.
    Writes a watch event the briefing turns into a one-click suggestion."""
    if not is_enabled(org_id, "pipeline_suggestions"):
        return 0
    candidates = q(
        """
        select d.id from deals d
        where d.org_id = %s and d.status = 'active'
          and d.stage in ('opportunity', 'qualification')
          and (select count(*) from activities a
               where a.deal_id = d.id and a.type in ('call', 'sms', 'email', 'mail')) >= 3
          and d.updated_at < now() - interval '10 days'
          and not exists (
            select 1 from watch_rule_events w
            where w.deal_id = d.id and w.rule_key = 'suggest_filter_out' and w.resolved_at is null
          )
        limit 25
        """,
        (org_id,),
    )
    for row in candidates:
        execute(
            "insert into watch_rule_events (org_id, rule_key, deal_id) values (%s, 'suggest_filter_out', %s)",
            (org_id, row["id"]),
        )
        log_activity(org_id, "automation", "Suggested move to filtered out after 3 attempts with no reply", deal_id=row["id"])
    return len(candidates)


def generate_weekly_report(org_id: str) -> dict | None:
    """Weekly summary: pipeline, conversion by stage, channel performance,
    cycle times. Stored in reports, surfaced in the app."""
    if not is_enabled(org_id, "weekly_report"):
        return None
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    pipeline = q(
        "select stage, count(*) as n, coalesce(sum(value), 0) as value from deals where org_id = %s and status = 'active' group by stage",
        (org_id,),
    )
    moved = q1(
        "select count(*) as n from activities where org_id = %s and type = 'stage_change' and created_at > now() - interval '7 days'",
        (org_id,),
    )
    new_opps = q1(
        "select count(*) as n from deals where org_id = %s and created_at > now() - interval '7 days'",
        (org_id,),
    )
    won = q1(
        "select count(*) as n, coalesce(sum(value), 0) as value from deals where org_id = %s and stage = 'closed_won' and updated_at > now() - interval '7 days'",
        (org_id,),
    )
    channels = q(
        "select coalesce(source_channel, 'untracked') as channel, count(*) as n from deals where org_id = %s and created_at > now() - interval '28 days' group by 1 order by n desc",
        (org_id,),
    )
    cycle = q1(
        """
        select avg(extract(epoch from (updated_at - created_at)) / 86400)::numeric(10,1) as days
        from deals where org_id = %s and stage = 'closed_won' and updated_at > now() - interval '90 days'
        """,
        (org_id,),
    )
    body = {
        "week_of": str(week_start),
        "pipeline": [dict(r) for r in pipeline],
        "stage_moves_7d": moved["n"] if moved else 0,
        "new_opportunities_7d": new_opps["n"] if new_opps else 0,
        "closed_won_7d": dict(won) if won else {},
        "channels_28d": [dict(r) for r in channels],
        "avg_cycle_days_90d": float(cycle["days"]) if cycle and cycle["days"] is not None else None,
    }
    execute(
        """
        insert into reports (org_id, kind, report_date, body) values (%s, 'weekly', %s, %s)
        on conflict (org_id, kind, report_date) do update set body = excluded.body
        """,
        (org_id, week_start, jsonb(body)),
    )
    log_activity(org_id, "automation", f"Weekly report generated for week of {week_start}")
    return body
