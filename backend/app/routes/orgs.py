"""Organization, team, role configuration, automation toggles."""
from fastapi import APIRouter, Depends, HTTPException

from ..auth import CurrentUser, get_current_user, hash_password
from ..config import get_settings
from ..db import q, q1, execute, jsonb, log_activity
from ..role_config import all_roles, resolve_module_flags
from ..schemas import InviteIn, ReconfigureIn, AutomationToggleIn
from ..services.automations import AUTOMATION_KEYS, settings_for, set_enabled

router = APIRouter(prefix="/api/org", tags=["org"])


@router.get("")
def get_org(user: CurrentUser = Depends(get_current_user)):
    org = q1("select id, name, plan, created_at from organizations where id = %s", (user.org_id,))
    org["members"] = q(
        "select id, email, full_name, role_key, created_at from users where org_id = %s order by created_at",
        (user.org_id,),
    )
    return org


@router.post("/invite", status_code=201)
def invite_member(body: InviteIn, user: CurrentUser = Depends(get_current_user)):
    """Teams share an org. Dev mode creates the member directly; supabase mode
    expects the member to sign in via Supabase and be moved into the org."""
    if get_settings().auth_mode != "dev":
        raise HTTPException(400, "On Supabase Auth, invite members from the Supabase dashboard or have them sign up and move them via support.")
    if q1("select id from users where email = %s", (body.email,)):
        raise HTTPException(409, "A user with this email already exists.")
    member = q1(
        "insert into users (org_id, email, full_name, password_hash, role_key) values (%s, %s, %s, %s, %s) returning id, email, full_name",
        (user.org_id, body.email, body.full_name, hash_password(body.password), user.role_key),
    )
    execute("insert into profiles (org_id, user_id, role_key) values (%s, %s, %s)", (user.org_id, member["id"], user.role_key))
    log_activity(user.org_id, "note", f"Team member added: {body.full_name}", created_by=user.id)
    return member


@router.get("/roles")
def list_roles():
    """The role catalog for settings and onboarding UI."""
    return {
        key: {"label": r["label"], "tier": r["tier"], "pillars": {k: v["label"] for k, v in r["pillars"].items()}}
        for key, r in all_roles().items()
    }


@router.post("/reconfigure")
def reconfigure(body: ReconfigureIn, user: CurrentUser = Depends(get_current_user)):
    """Re-flip the account's flags to another role. Configuration, not
    generation: no data is touched, the same OS renders differently."""
    if body.role_key not in all_roles():
        raise HTTPException(422, "Unknown role")
    flags = resolve_module_flags(body.role_key, body.secondary_roles)
    profile = q1(
        """
        update profiles set role_key = %s, secondary_roles = %s, module_flags = %s
        where org_id = %s and user_id = %s returning *
        """,
        (body.role_key, jsonb(body.secondary_roles), jsonb(flags), user.org_id, user.id),
    )
    if not profile:
        raise HTTPException(404, "Profile not found")
    execute("update users set role_key = %s where id = %s", (body.role_key, user.id))
    log_activity(user.org_id, "note", f"Workspace reconfigured to {flags['label']}", created_by=user.id)
    return {"ok": True, "module_flags": flags}


from pydantic import BaseModel, Field
from typing import Any, Optional


class ProfilePatchIn(BaseModel):
    buy_box: Optional[dict[str, Any]] = None
    markets: Optional[list[str]] = None
    goals: Optional[dict[str, Any]] = None
    bottleneck: Optional[str] = Field(default=None, max_length=1000)
    acquisition_strategy: Optional[str] = Field(default=None, max_length=1000)
    exit_strategy: Optional[str] = Field(default=None, max_length=1000)
    capital_range: Optional[str] = Field(default=None, max_length=200)
    gci_level: Optional[str] = Field(default=None, max_length=200)


@router.patch("/profile")
def patch_profile(body: ProfilePatchIn, user: CurrentUser = Depends(get_current_user)):
    data = body.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(422, "Nothing to update")
    sets = ", ".join(f"{k} = %s" for k in data)
    vals = [jsonb(v) if isinstance(v, (dict, list)) else v for v in data.values()]
    row = q1(
        f"update profiles set {sets} where org_id = %s and user_id = %s returning role_key, buy_box, markets, goals",
        vals + [user.org_id, user.id],
    )
    if not row:
        raise HTTPException(404, "Profile not found")
    return row


@router.get("/automations")
def get_automations(user: CurrentUser = Depends(get_current_user)):
    return {"keys": AUTOMATION_KEYS, "settings": settings_for(user.org_id)}


@router.post("/automations")
def toggle_automation(body: AutomationToggleIn, user: CurrentUser = Depends(get_current_user)):
    if body.automation_key not in AUTOMATION_KEYS:
        raise HTTPException(422, "Unknown automation")
    set_enabled(user.org_id, body.automation_key, body.enabled)
    log_activity(
        user.org_id, "automation",
        f"Automation {body.automation_key} turned {'on' if body.enabled else 'off'}",
        created_by=user.id,
    )
    return {"ok": True, "settings": settings_for(user.org_id)}


@router.get("/reports")
def list_reports(user: CurrentUser = Depends(get_current_user)):
    return q(
        "select id, kind, report_date, body, created_at from reports where org_id = %s order by report_date desc limit 12",
        (user.org_id,),
    )
