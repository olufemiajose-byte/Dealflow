"""The daily briefing and its one-click actions."""
from fastapi import APIRouter, Depends

from ..auth import CurrentUser, get_current_user
from ..db import q
from ..schemas import BriefingActionIn
from ..services.actions import execute_action
from ..services.briefing import get_or_build_today, build_briefing

router = APIRouter(prefix="/api/briefings", tags=["briefings"])


@router.get("/today")
def today(user: CurrentUser = Depends(get_current_user)):
    return get_or_build_today(user.org_id, user.id)


@router.post("/rebuild")
def rebuild(user: CurrentUser = Depends(get_current_user)):
    return build_briefing(user.org_id, user.id)


@router.get("/history")
def history(user: CurrentUser = Depends(get_current_user)):
    return q(
        "select briefing_date, body from briefings where org_id = %s and user_id = %s order by briefing_date desc limit 14",
        (user.org_id, user.id),
    )


@router.post("/action")
def briefing_action(body: BriefingActionIn, user: CurrentUser = Depends(get_current_user)):
    """Accepting a briefing item commits the suggested write."""
    return execute_action(user, body.action)
