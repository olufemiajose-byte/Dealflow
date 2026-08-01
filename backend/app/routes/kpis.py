"""KPI snapshots and dashboard data."""
from fastapi import APIRouter, Depends

from ..auth import CurrentUser, get_current_user
from ..db import q, q1
from ..services.kpi import snapshot_org

router = APIRouter(prefix="/api/kpis", tags=["kpis"])


@router.get("/current")
def current(user: CurrentUser = Depends(get_current_user)):
    """Live metrics, computed now (and stored as today's snapshot)."""
    return snapshot_org(user.org_id)


@router.get("/history")
def history(user: CurrentUser = Depends(get_current_user)):
    return q(
        "select snapshot_date, metrics from kpi_snapshots where org_id = %s order by snapshot_date desc limit 90",
        (user.org_id,),
    )


@router.get("/dashboard")
def dashboard(user: CurrentUser = Depends(get_current_user)):
    """Everything the dashboard needs in one call."""
    metrics = snapshot_org(user.org_id)
    profile = q1(
        "select role_key, module_flags, goals from profiles where org_id = %s and user_id = %s",
        (user.org_id, user.id),
    ) or {}
    tasks_due = q(
        "select t.id, t.title, t.due_date, t.deal_id, d.title as deal_title from tasks t left join deals d on d.id = t.deal_id where t.org_id = %s and not t.done and t.due_date <= current_date order by t.due_date limit 10",
        (user.org_id,),
    )
    defects = q(
        """
        select id, title from deals where org_id = %s and status = 'active'
          and stage not in ('closed_won','closed_lost','filtered_out')
          and (next_action is null or next_action = '' or next_action_due is null or next_action_due < current_date)
        limit 10
        """,
        (user.org_id,),
    )
    recent = q(
        "select a.type, a.summary, a.created_at, d.title as deal_title from activities a left join deals d on d.id = a.deal_id where a.org_id = %s order by a.created_at desc limit 15",
        (user.org_id,),
    )
    capital = q1(
        """
        select coalesce(sum(case when stage = 'closed_won' then value end), 0) as returned,
               coalesce(sum(case when status = 'active' and stage in ('contract','due_diligence','closing') then value end), 0) as deployed
        from deals where org_id = %s
        """,
        (user.org_id,),
    )
    return {
        "metrics": metrics,
        "widgets": (profile.get("module_flags") or {}).get("dashboard_widgets", []),
        "role_key": profile.get("role_key"),
        "tasks_due": tasks_due,
        "defects": defects,
        "recent_activity": recent,
        "capital": {"deployed": float(capital["deployed"]), "returned": float(capital["returned"])},
    }
