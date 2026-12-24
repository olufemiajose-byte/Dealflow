"""The nightly loop. Runnable as a Render cron job or via the protected
admin endpoint.

Per org: staleness and defect checks feed watch events, watch rules fire,
KPIs snapshot, follow-up drafts queue, pipeline suggestions post, briefings
pre-generate for every member. Mondays add the weekly report.

    python -m app.jobs.nightly
"""
import logging
from datetime import date

from ..db import q
from ..services import automations
from ..services.briefing import build_briefing
from ..services.kpi import snapshot_org
from ..services.watch_rules import evaluate_org
from ..services.connectors import sync_registry
from ..services.investigation import run_investigation
from ..services.membership import ensure_membership
from ..services.memory import refresh_from_operating_data

log = logging.getLogger("dealflow.nightly")


def run_for_org(org_id: str) -> dict:
    result = {"org_id": str(org_id)}
    result["watch_events_fired"] = evaluate_org(org_id)
    snapshot_org(org_id)
    sync_registry(org_id)
    refresh_from_operating_data(org_id)
    ensure_membership(org_id)
    investigation = run_investigation(org_id, None, prompt="overnight diagnostic", trigger="nightly")
    result["investigation_id"] = str(investigation["id"]) if investigation else None
    result["follow_up_drafts"] = automations.queue_follow_up_drafts(org_id)
    result["pipeline_suggestions"] = automations.suggest_pipeline_moves(org_id)
    users = q("select id from users where org_id = %s", (org_id,))
    for u in users:
        build_briefing(org_id, str(u["id"]))
    result["briefings"] = len(users)
    if date.today().weekday() == 0:
        automations.generate_weekly_report(org_id)
        result["weekly_report"] = True
    return result


def run_all() -> list[dict]:
    orgs = q("select id from organizations")
    results = []
    for org in orgs:
        try:
            results.append(run_for_org(str(org["id"])))
        except Exception:
            log.exception("nightly failed for org %s", org["id"])
    return results


if __name__ == "__main__":
    from ..middleware import setup_logging
    setup_logging()
    out = run_all()
    log.info("nightly complete for %d orgs", len(out))
