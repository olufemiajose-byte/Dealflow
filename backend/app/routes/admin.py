"""Protected job triggers. The Render cron hits these with CRON_SECRET."""
from fastapi import APIRouter, Header, HTTPException, Depends

from ..auth import CurrentUser, get_current_user
from ..config import get_settings
from ..jobs.nightly import run_all, run_for_org
from ..services.automations import generate_weekly_report

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _check_secret(x_cron_secret: str | None):
    s = get_settings()
    if not s.cron_secret or x_cron_secret != s.cron_secret:
        raise HTTPException(403, "Forbidden")


@router.post("/run-nightly")
def run_nightly(x_cron_secret: str | None = Header(default=None)):
    _check_secret(x_cron_secret)
    return {"results": run_all()}


@router.post("/run-nightly/me")
def run_nightly_for_me(user: CurrentUser = Depends(get_current_user)):
    """Let an org run its own nightly loop on demand (used by the UI's
    refresh, and by the smoke test)."""
    return run_for_org(user.org_id)


@router.post("/run-weekly-report/me")
def run_weekly_for_me(user: CurrentUser = Depends(get_current_user)):
    report = generate_weekly_report(user.org_id)
    return {"report": report}
