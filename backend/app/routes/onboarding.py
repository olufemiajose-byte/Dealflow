"""Onboarding. The adaptive interview, profile write, and workspace reveal."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth import CurrentUser, get_current_user
from ..db import q1, execute, jsonb, log_activity
from ..role_config import all_roles, resolve_module_flags
from ..schemas import InterviewTurnIn
from ..services.interviewer import interview_turn
from ..services.knowledge import add_item

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])


class CompleteIn(BaseModel):
    profile: dict
    transcript: list[dict] = Field(default_factory=list, max_length=400)


@router.post("/interview")
def interview(body: InterviewTurnIn, user: CurrentUser = Depends(get_current_user)):
    return interview_turn(user.org_id, user.id, body.messages)


@router.post("/complete")
def complete(body: CompleteIn, user: CurrentUser = Depends(get_current_user)):
    """Write the profile, copy the role configuration into module flags, store
    the transcript as permanent AI context."""
    p = body.profile
    role_key = p.get("role_key")
    if role_key not in all_roles():
        raise HTTPException(422, "Unknown role_key")
    secondary = [r for r in p.get("secondary_roles", []) if r in all_roles() and r != role_key]
    flags = resolve_module_flags(role_key, secondary)
    execute(
        """
        update profiles set role_key = %s, secondary_roles = %s, markets = %s, goals = %s,
          experience_level = %s, team_size = %s, capital_range = %s, gci_level = %s,
          bottleneck = %s, acquisition_strategy = %s, exit_strategy = %s,
          replaced_software = %s, buy_box = %s, module_flags = %s,
          onboarding_transcript = %s, completed_at = now()
        where org_id = %s and user_id = %s
        """,
        (
            role_key, jsonb(secondary), jsonb(p.get("markets", [])), jsonb(p.get("goals", {})),
            p.get("experience_level"), p.get("team_size"), p.get("capital_range"), p.get("gci_level"),
            p.get("bottleneck"), p.get("acquisition_strategy"), p.get("exit_strategy"),
            jsonb(p.get("replaced_software", [])), jsonb(p.get("buy_box", {})), jsonb(flags),
            jsonb(body.transcript), user.org_id, user.id,
        ),
    )
    execute("update users set role_key = %s where id = %s", (role_key, user.id))

    # The transcript is permanent context for the AI from this day forward.
    transcript_text = "\n".join(
        f"{m.get('role', 'user')}: {m.get('content', '')}" for m in body.transcript
    )
    if transcript_text.strip():
        add_item(user.org_id, "transcript", f"Onboarding interview transcript.\n{transcript_text[:100000]}", source_ref=f"onboarding:{user.id}")
    profile_summary = (
        f"Operating profile. Role: {flags['label']}. Markets: {p.get('markets')}. "
        f"12-month goal: {p.get('goals', {}).get('twelve_month')}. Experience: {p.get('experience_level')}. "
        f"Team: {p.get('team_size')}. Capital: {p.get('capital_range') or p.get('gci_level')}. "
        f"Bottleneck: {p.get('bottleneck')}. Acquisition: {p.get('acquisition_strategy')}. "
        f"Exit: {p.get('exit_strategy')}. Replacing: {p.get('replaced_software')}."
    )
    add_item(user.org_id, "criteria", profile_summary, source_ref=f"profile:{user.id}")
    log_activity(user.org_id, "ai_action", f"Workspace configured as {flags['label']}", created_by=user.id)
    return {"ok": True, "module_flags": flags}


@router.get("/reveal")
def reveal(user: CurrentUser = Depends(get_current_user)):
    """The workspace reveal: here is your operating system, in their language,
    with their modules unlocked. Everything else is absent."""
    profile = q1(
        "select role_key, secondary_roles, module_flags, markets, goals, completed_at from profiles where org_id = %s and user_id = %s",
        (user.org_id, user.id),
    )
    if not profile or not profile.get("completed_at"):
        raise HTTPException(404, "Onboarding not complete")
    flags = profile["module_flags"]
    return {
        "headline": "Here is your operating system.",
        "role_label": flags.get("label"),
        "tier": flags.get("tier"),
        "pillar_order": flags.get("pillar_order"),
        "pillars": flags.get("pillars"),
        "markets": profile.get("markets"),
        "goal": (profile.get("goals") or {}).get("twelve_month"),
        "module_flags": flags,
    }
