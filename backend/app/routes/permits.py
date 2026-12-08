"""Developer and homebuilder permit follow-through API.

Authenticated, tenant-scoped endpoints for evaluating recorded permit deadlines
and blockers, listing flagged permit deals, and confirming proposed actions via
the shared services/actions.py confirmation path.
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import CurrentUser, get_current_user
from ..schemas import ExecuteActionIn
from ..services.actions import execute_action
from ..services.permit_followthrough import (
    ALLOWED_PERMIT_ACTIONS,
    PermitFollowThroughIn,
    list_flagged_permit_deals,
    run_permit_followthrough,
)

router = APIRouter(prefix="/api/permits", tags=["permits"])


@router.post("/follow-through")
def follow_through(body: PermitFollowThroughIn, user: CurrentUser = Depends(get_current_user)):
    """Evaluate recorded permit deadlines/blockers and return proposed actions."""
    return run_permit_followthrough(user.org_id, body, user_id=user.id)


@router.get("/flagged")
def flagged_permits(
    user: CurrentUser = Depends(get_current_user),
    due_soon_days: int = Query(default=7, ge=1, le=90),
):
    """List active org projects with overdue, due-soon, or blocked permit items."""
    return {
        "skill": "developer_permit_followthrough",
        "due_soon_days": due_soon_days,
        "items": list_flagged_permit_deals(user.org_id, due_soon_days=due_soon_days),
    }


@router.post("/confirm-action")
def confirm_action(body: ExecuteActionIn, user: CurrentUser = Depends(get_current_user)):
    """Commit a user-confirmed permit follow-through write via services/actions.py."""
    action_type = body.action.get("type")
    if action_type not in ALLOWED_PERMIT_ACTIONS:
        raise HTTPException(
            422,
            f"Unsupported permit follow-through action type: {action_type}. "
            f"Allowed: {', '.join(sorted(ALLOWED_PERMIT_ACTIONS))}",
        )
    return execute_action(user, body.action)
