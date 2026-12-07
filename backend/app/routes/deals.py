"""The pipeline. Every deal carries the heartbeat: score, owner, probability,
next action. Stage moves run the stage-entry automations and are logged."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import CurrentUser, get_current_user
from ..db import q, q1, execute, log_activity
from ..schemas import DealIn, DealUpdate, StageMoveIn, STAGES
from ..role_config import stage_checklist
from ..services.automations import on_stage_entered
from ..services.datatree import enrich_property

router = APIRouter(prefix="/api/deals", tags=["deals"])


@router.get("")
def list_deals(
    user: CurrentUser = Depends(get_current_user),
    stage: str | None = Query(default=None),
    pillar: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=500, le=2000),
):
    sql = """
        select d.*, c.first_name || ' ' || c.last_name as contact_name,
               p.address as property_address, p.county as property_county,
               p.lat as property_lat, p.lng as property_lng,
               u.full_name as owner_name
        from deals d
        left join contacts c on c.id = d.primary_contact_id
        left join properties p on p.id = d.property_id
        left join users u on u.id = d.owner_user_id
        where d.org_id = %s
    """
    params: list = [user.org_id]
    if stage:
        sql += " and d.stage = %s"
        params.append(stage)
    if pillar:
        sql += " and d.pillar = %s"
        params.append(pillar)
    if status:
        sql += " and d.status = %s"
        params.append(status)
    sql += " order by d.updated_at desc limit %s"
    params.append(limit)
    return q(sql, params)


@router.post("", status_code=201)
def create_deal(body: DealIn, user: CurrentUser = Depends(get_current_user)):
    if body.stage not in STAGES:
        raise HTTPException(422, "Unknown stage")
    owner = body.owner_user_id or user.id
    if not q1("select id from users where id = %s and org_id = %s", (owner, user.org_id)):
        raise HTTPException(422, "Owner must be a member of your organization")
    deal = q1(
        """
        insert into deals (org_id, title, role_context, pillar, stage, property_id,
                           primary_contact_id, value, score, probability, next_action,
                           next_action_due, owner_user_id, source_channel)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        returning *
        """,
        (
            user.org_id, body.title, body.role_context or user.role_key, body.pillar,
            body.stage, body.property_id, body.primary_contact_id, body.value,
            body.score, body.probability,
            body.next_action or "Make first contact",
            body.next_action_due or date.today() + timedelta(days=2),
            owner, body.source_channel,
        ),
    )
    log_activity(user.org_id, "note", f"Deal created: {body.title}", deal_id=deal["id"], created_by=user.id)
    return deal


@router.get("/defects")
def deal_defects(user: CurrentUser = Depends(get_current_user)):
    """Heartbeat enforcement. Score, owner, and probability are NOT NULL in the
    schema; what can drift is the next action. Any deal missing one, or overdue,
    is a defect."""
    return q(
        """
        select id, title, stage, next_action, next_action_due,
          case
            when next_action is null or next_action = '' then 'missing_next_action'
            when next_action_due is null then 'missing_due_date'
            when next_action_due < current_date then 'overdue_next_action'
          end as defect
        from deals
        where org_id = %s and status = 'active'
          and stage not in ('closed_won', 'closed_lost', 'filtered_out')
          and (next_action is null or next_action = '' or next_action_due is null
               or next_action_due < current_date)
        order by next_action_due nulls first
        """,
        (user.org_id,),
    )


@router.get("/{deal_id}")
def get_deal(deal_id: str, user: CurrentUser = Depends(get_current_user)):
    deal = q1(
        """
        select d.*, u.full_name as owner_name
        from deals d left join users u on u.id = d.owner_user_id
        where d.id = %s and d.org_id = %s
        """,
        (deal_id, user.org_id),
    )
    if not deal:
        raise HTTPException(404, "Deal not found")
    deal["tasks"] = q("select * from tasks where deal_id = %s and org_id = %s order by done, due_date nulls last", (deal_id, user.org_id))
    deal["notes"] = q("select * from notes where deal_id = %s and org_id = %s order by created_at desc", (deal_id, user.org_id))
    deal["documents"] = q("select id, doc_type, title, generated, template_key, created_at from documents where deal_id = %s and org_id = %s order by created_at desc", (deal_id, user.org_id))
    deal["activities"] = q("select * from activities where deal_id = %s and org_id = %s order by created_at desc limit 100", (deal_id, user.org_id))
    if deal.get("property_id"):
        prop = q1("select * from properties where id = %s and org_id = %s", (deal["property_id"], user.org_id))
        deal["property"] = enrich_property(prop) if prop else None
    if deal.get("primary_contact_id"):
        deal["contact"] = q1("select * from contacts where id = %s and org_id = %s", (deal["primary_contact_id"], user.org_id))
    return deal


@router.patch("/{deal_id}")
def update_deal(deal_id: str, body: DealUpdate, user: CurrentUser = Depends(get_current_user)):
    existing = q1("select * from deals where id = %s and org_id = %s", (deal_id, user.org_id))
    if not existing:
        raise HTTPException(404, "Deal not found")
    data = body.model_dump(exclude_unset=True, exclude_none=False)
    data = {k: v for k, v in data.items() if v is not None or k in ("next_action_due", "value")}
    if "stage" in data and data["stage"] not in STAGES:
        raise HTTPException(422, "Unknown stage")
    if not data:
        return existing
    sets = ", ".join(f"{k} = %s" for k in data)
    deal = q1(
        f"update deals set {sets} where id = %s and org_id = %s returning *",
        list(data.values()) + [deal_id, user.org_id],
    )
    if "stage" in data and data["stage"] != existing["stage"]:
        on_stage_entered(user.org_id, deal, data["stage"], user.id)
    return deal


@router.post("/{deal_id}/move")
def move_stage(deal_id: str, body: StageMoveIn, user: CurrentUser = Depends(get_current_user)):
    if body.stage not in STAGES:
        raise HTTPException(422, "Unknown stage")
    existing = q1("select * from deals where id = %s and org_id = %s", (deal_id, user.org_id))
    if not existing:
        raise HTTPException(404, "Deal not found")
    status = "active"
    if body.stage == "closed_won":
        status = "won"
    elif body.stage == "closed_lost":
        status = "lost"
    elif body.stage == "filtered_out":
        status = "filtered"
    deal = q1(
        "update deals set stage = %s, status = %s where id = %s and org_id = %s returning *",
        (body.stage, status, deal_id, user.org_id),
    )
    on_stage_entered(user.org_id, deal, body.stage, user.id)
    return deal


@router.delete("/{deal_id}", status_code=204)
def delete_deal(deal_id: str, user: CurrentUser = Depends(get_current_user)):
    n = execute("delete from deals where id = %s and org_id = %s", (deal_id, user.org_id))
    if not n:
        raise HTTPException(404, "Deal not found")


@router.get("/{deal_id}/checklist/{stage}")
def get_stage_checklist(deal_id: str, stage: str, user: CurrentUser = Depends(get_current_user)):
    deal = q1("select role_context from deals where id = %s and org_id = %s", (deal_id, user.org_id))
    if not deal:
        raise HTTPException(404, "Deal not found")
    return {"stage": stage, "items": stage_checklist(deal["role_context"], stage)}
