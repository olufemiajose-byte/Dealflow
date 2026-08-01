"""KPI snapshots. Nightly per org: deals per stage, pipeline value, new
opportunities, conversion rates, marketing volume by channel, cycle times.
Powers dashboards and the COO's trend lines."""
from datetime import date

from ..db import q, q1, execute, jsonb


def snapshot_org(org_id: str, snapshot_date: date | None = None) -> dict:
    snapshot_date = snapshot_date or date.today()
    per_stage = {
        r["stage"]: {"count": r["n"], "value": float(r["value"])}
        for r in q(
            "select stage, count(*) as n, coalesce(sum(value), 0) as value from deals where org_id = %s and status = 'active' group by stage",
            (org_id,),
        )
    }
    pipeline_value = sum(v["value"] for v in per_stage.values())
    weighted_value = q1(
        "select coalesce(sum(value * probability), 0) as v from deals where org_id = %s and status = 'active'",
        (org_id,),
    )["v"]
    new_opps = q1(
        "select count(*) as n from deals where org_id = %s and created_at > now() - interval '1 day'",
        (org_id,),
    )["n"]
    new_opps_7d = q1(
        "select count(*) as n from deals where org_id = %s and created_at > now() - interval '7 days'",
        (org_id,),
    )["n"]
    total = q1("select count(*) as n from deals where org_id = %s", (org_id,))["n"]
    won = q1("select count(*) as n from deals where org_id = %s and stage = 'closed_won'", (org_id,))["n"]
    offers = q1(
        "select count(*) as n from deals where org_id = %s and stage in ('offer','negotiation','contract','due_diligence','closing','disposition','closed_won')",
        (org_id,),
    )["n"]
    marketing = {
        r["type"]: r["n"]
        for r in q(
            "select type::text, count(*) as n from activities where org_id = %s and type in ('sms','mail','email','call') and created_at > now() - interval '7 days' group by type",
            (org_id,),
        )
    }
    campaign_pieces = q1(
        "select coalesce(sum(jsonb_array_length(pieces)), 0) as n from campaigns where org_id = %s and status != 'archived'",
        (org_id,),
    )["n"]
    cycle = q1(
        """
        select avg(extract(epoch from (updated_at - created_at)) / 86400)::numeric(10,1) as days
        from deals where org_id = %s and stage = 'closed_won' and updated_at > now() - interval '90 days'
        """,
        (org_id,),
    )
    buyer_pipeline = q1(
        "select count(*) as n from contacts where org_id = %s and contact_type = 'buyer'",
        (org_id,),
    )["n"]
    won_value_month = q1(
        "select coalesce(sum(value), 0) as v from deals where org_id = %s and stage = 'closed_won' and updated_at > date_trunc('month', now())",
        (org_id,),
    )["v"]
    capital_deployed = q1(
        "select coalesce(sum(value), 0) as v from deals where org_id = %s and status = 'active' and stage in ('contract','due_diligence','closing')",
        (org_id,),
    )["v"]
    metrics = {
        "per_stage": per_stage,
        "pipeline_value": float(pipeline_value),
        "weighted_pipeline_value": float(weighted_value),
        "new_opportunities_1d": new_opps,
        "new_opportunities_7d": new_opps_7d,
        "conversion": {
            "lead_to_offer": round(offers / total, 3) if total else 0,
            "lead_to_won": round(won / total, 3) if total else 0,
        },
        "marketing_volume_7d": marketing,
        "campaign_pieces": campaign_pieces,
        "avg_cycle_days_90d": float(cycle["days"]) if cycle and cycle["days"] is not None else None,
        "buyer_pipeline": buyer_pipeline,
        "won_value_this_month": float(won_value_month),
        "capital_deployed": float(capital_deployed),
    }
    execute(
        """
        insert into kpi_snapshots (org_id, snapshot_date, metrics) values (%s, %s, %s)
        on conflict (org_id, snapshot_date) do update set metrics = excluded.metrics
        """,
        (org_id, snapshot_date, jsonb(metrics)),
    )
    return metrics


def latest_two(org_id: str) -> tuple[dict | None, dict | None]:
    rows = q(
        "select metrics from kpi_snapshots where org_id = %s order by snapshot_date desc limit 2",
        (org_id,),
    )
    today = rows[0]["metrics"] if rows else None
    prev = rows[1]["metrics"] if len(rows) > 1 else None
    return today, prev


def month_ago(org_id: str) -> dict | None:
    row = q1(
        "select metrics from kpi_snapshots where org_id = %s and snapshot_date <= current_date - 28 order by snapshot_date desc limit 1",
        (org_id,),
    )
    return row["metrics"] if row else None
