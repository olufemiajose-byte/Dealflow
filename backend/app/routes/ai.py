"""The AI COO: chat, confirmed writes, underwriting, county research, usage."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth import CurrentUser, get_current_user
from ..db import q, q1
from ..schemas import ChatIn, ExecuteActionIn, UnderwriteIn
from ..services.actions import execute_action
from ..services.coo import chat as coo_chat
from ..services.deal_review import ReviewTarget, chat_review_by_title, list_review_criteria, review_deal
from ..services.land_engine import county_research
from ..services.underwriter import underwrite_deal

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.post("/chat")
def chat(body: ChatIn, user: CurrentUser = Depends(get_current_user)):
    if not body.messages:
        raise HTTPException(422, "Send at least one message")
    review = chat_review_by_title(user.org_id, user.id, body.messages)
    if isinstance(review, ReviewTarget):
        return coo_chat(user.org_id, user.id, body.messages, review_target=review)
    if review is not None:
        return review
    return coo_chat(user.org_id, user.id, body.messages)


@router.post("/coach")
def coach(body: ChatIn, user: CurrentUser = Depends(get_current_user)):
    """Support and training: best practices for the caller's identity,
    blended with the org's own SOPs. Reads nothing from the pipeline and
    writes nothing."""
    from ..services.coach import coach_chat
    if not body.messages:
        raise HTTPException(422, "Send at least one message")
    return coach_chat(user.org_id, user.id, body.messages)


@router.post("/execute")
def execute(body: ExecuteActionIn, user: CurrentUser = Depends(get_current_user)):
    """Commit a write the user confirmed in the UI."""
    return execute_action(user, body.action)


class DealReviewIn(BaseModel):
    deal_id: UUID
    criteria: str = Field(default="", max_length=4000)
    criteria_id: UUID | None = None


@router.post("/skills/deal-review")
def deal_review(body: DealReviewIn, user: CurrentUser = Depends(get_current_user)):
    return review_deal(user.org_id, user.id, str(body.deal_id), body.criteria, body.criteria_id)


@router.get("/skills/deal-review/criteria")
def deal_review_criteria(user: CurrentUser = Depends(get_current_user)):
    return list_review_criteria(user.org_id)


@router.post("/underwrite")
def underwrite(body: UnderwriteIn, user: CurrentUser = Depends(get_current_user)):
    result = underwrite_deal(user.org_id, user.id, body.deal_id, body.calculator, body.inputs)
    if "error" in result:
        raise HTTPException(422, result["error"])
    return result


class CountyResearchIn(BaseModel):
    county: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=2)


@router.post("/county-research")
def research(body: CountyResearchIn, user: CurrentUser = Depends(get_current_user)):
    profile = q1("select buy_box from profiles where org_id = %s and user_id = %s", (user.org_id, user.id)) or {}
    return county_research(user.org_id, user.id, body.county.title(), body.state.upper(), profile.get("buy_box"))


@router.get("/usage")
def usage(user: CurrentUser = Depends(get_current_user)):
    return q(
        """
        select usage_date, model, sum(input_tokens) as input_tokens,
               sum(output_tokens) as output_tokens, sum(requests) as requests
        from ai_usage where org_id = %s and usage_date > current_date - 30
        group by usage_date, model order by usage_date desc
        """,
        (user.org_id,),
    )
