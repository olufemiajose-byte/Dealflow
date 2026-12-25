"""Signed-in platform APIs: intelligence, work, connections, academy, membership, network."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field

from ..auth import CurrentUser, get_current_user
from ..services.academy import list_playbooks, list_runs, run_playbook
from ..services.analytical_sdk import call_tool, list_tools
from ..services.connector_engine import (
    adapter_start, connect_api_key, connection_detail, disconnect, list_engine_connections,
    oauth_callback, oauth_start, refresh_oauth, sync_connection, update_permissions,
)
from ..services.connectors import workspace_data_mode
from ..services.csv_import import import_csv
from ..services.execution import decide_approval, list_work, verify_execution
from ..services.investigation import current_finding, get_investigation, latest_finding, list_investigations, run_investigation
from ..services.memory import list_facts, refresh_from_operating_data
from ..services.membership import (
    decide_introduction, ensure_membership, network_snapshot, prepare_csm_agenda,
    request_introduction, save_company_profile, toggle_onboarding_step, toggle_rsvp,
)
from ..services.membership_checkout import create_membership_checkout
from ..services.proactivity import (
    decide_escalation, evaluate_triggers, preview_brief, snapshot as proactivity_snapshot,
    update_settings, update_trigger,
)
from ..services.routines import ensure_routines, list_routines, run_routine, update_routine
from ..services.routing import route_capability
from ..services.threads import create_thread, get_thread, list_threads, save_attachment
from ..services.website import analyze_url

router = APIRouter(prefix="/api", tags=["platform"])


class InvestigateIn(BaseModel):
    prompt: str = Field(default="", max_length=4000)
    capability: str | None = None


class DecisionIn(BaseModel):
    decision: str


class VerifyIn(BaseModel):
    measured_impact: float | None = None


class ApiKeyIn(BaseModel):
    api_key: str = Field(min_length=8, max_length=400)
    account_sid: str | None = None
    host: str | None = None
    from_number: str | None = None
    messaging_service_sid: str | None = None


class PermissionsIn(BaseModel):
    read: bool = True
    write: bool = False
    monitor: bool = False


class CsvIn(BaseModel):
    filename: str = "snapshot.csv"
    content: str
    kind: str | None = None


class AdapterIn(BaseModel):
    adapter: str


class ProactivitySettingsIn(BaseModel):
    materiality_sms: float | None = None
    materiality_voice: float | None = None
    quiet_hours_start: int | None = None
    quiet_hours_end: int | None = None
    timezone: str | None = None
    consent: dict | None = None
    owner_phone: str | None = None
    owner_email: str | None = None
    owner_whatsapp: str | None = None
    owner_imessage: str | None = None
    slack_webhook_url: str | None = None
    slack_channel: str | None = None
    email_webhook_url: str | None = None
    funnel_url: str | None = None


class TriggerPatch(BaseModel):
    enabled: bool | None = None


class EscalationDecisionIn(BaseModel):
    decision: str


class MembershipCheckoutIn(BaseModel):
    application_id: str = Field(min_length=8, max_length=80)
    email: EmailStr


class RoutinePatch(BaseModel):
    enabled: bool | None = None
    quiet_hours_start: int | None = None
    quiet_hours_end: int | None = None
    threshold: dict | None = None
    escalation: dict | None = None
    timezone: str | None = None


class ThreadIn(BaseModel):
    title: str = "Intelligence thread"


class AttachmentIn(BaseModel):
    filename: str
    content: str
    thread_id: str | None = None
    content_type: str | None = None


class AnalyzeIn(BaseModel):
    url: str = Field(min_length=3, max_length=400)


class IntroIn(BaseModel):
    target_label: str
    circle_slug: str | None = None


class IntroDecisionIn(BaseModel):
    status: str


class OnboardingToggleIn(BaseModel):
    complete: bool = True


class ProfileIn(BaseModel):
    legal_name: str | None = None
    website: str | None = None
    industry: str | None = None
    annual_revenue: float | None = None
    employees: int | None = None
    goals: str | None = None
    constraints: str | None = None
    team_notes: str | None = None
    learned_outcomes: str | None = None


class ToolIn(BaseModel):
    name: str
    arguments: dict = Field(default_factory=dict)


@router.get("/intelligence/home")
def intelligence_home(user: CurrentUser = Depends(get_current_user)):
    refresh_from_operating_data(user.org_id)
    facts = list_facts(user.org_id)
    finding = current_finding(user.org_id, user.id)
    heartbeat = next((row for row in ensure_routines(user.org_id) if row["routine_key"] == "heartbeat"), None)
    if heartbeat and not heartbeat.get("last_run_at"):
        run_routine(user.org_id, user.id, "heartbeat", force=True)
    snap = proactivity_snapshot(user.org_id)
    if not snap.get("escalations"):
        evaluate_triggers(user.org_id, user.id, force=True)
        snap = proactivity_snapshot(user.org_id)
        finding = latest_finding(user.org_id) or finding
        if finding and finding.get("id"):
            finding = get_investigation(user.org_id, str(finding["id"])) or finding
    return {
        "data_mode": workspace_data_mode(user.org_id),
        "finding": finding,
        "facts": facts,
        "connections": list_engine_connections(user.org_id),
        "threads": list_threads(user.org_id, user.id),
        "pulse": snap["pulse"],
        "proactivity": snap,
    }


@router.post("/intelligence/investigate")
def investigate(body: InvestigateIn, user: CurrentUser = Depends(get_current_user)):
    cap = body.capability or route_capability(body.prompt)
    return run_investigation(user.org_id, user.id, prompt=body.prompt, trigger="chat", capability=cap)


@router.get("/intelligence/investigations")
def investigations(user: CurrentUser = Depends(get_current_user)):
    return list_investigations(user.org_id)


@router.get("/intelligence/investigations/{investigation_id}")
def investigation_detail(investigation_id: str, user: CurrentUser = Depends(get_current_user)):
    row = get_investigation(user.org_id, investigation_id)
    if not row:
        raise HTTPException(404, "Investigation not found")
    return row


@router.get("/intelligence/threads")
def threads(user: CurrentUser = Depends(get_current_user)):
    return {"threads": list_threads(user.org_id, user.id)}


@router.post("/intelligence/threads")
def thread_create(body: ThreadIn, user: CurrentUser = Depends(get_current_user)):
    return create_thread(user.org_id, user.id, body.title)


@router.get("/intelligence/threads/{thread_id}")
def thread_detail(thread_id: str, user: CurrentUser = Depends(get_current_user)):
    return get_thread(user.org_id, user.id, thread_id)


@router.post("/intelligence/attachments")
def attachment_create(body: AttachmentIn, user: CurrentUser = Depends(get_current_user)):
    parsed = body.content
    if body.filename.lower().endswith(".csv"):
        imported = import_csv(user.org_id, user.id, body.filename, body.content)
        parsed = f"Imported {imported['inserted']} rows from {body.filename}."
    saved = save_attachment(user.org_id, user.id, body.filename, parsed, body.thread_id, body.content_type)
    return {"attachment": saved, "parsed": parsed[:500]}


@router.get("/intelligence/tools")
def intelligence_tools(user: CurrentUser = Depends(get_current_user)):
    return {"tools": list_tools()}


@router.post("/intelligence/tools/call")
def intelligence_tool_call(body: ToolIn, user: CurrentUser = Depends(get_current_user)):
    try:
        return call_tool(user.org_id, user.id, body.name, body.arguments)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/work")
def work(user: CurrentUser = Depends(get_current_user)):
    return list_work(user.org_id)


@router.post("/work/approvals/{approval_id}")
def approval_decide(approval_id: str, body: DecisionIn, user: CurrentUser = Depends(get_current_user)):
    return decide_approval(user, approval_id, body.decision)


@router.post("/work/executions/{execution_id}/verify")
def execution_verify(execution_id: str, body: VerifyIn | None = None, user: CurrentUser = Depends(get_current_user)):
    payload = body or VerifyIn()
    return verify_execution(user.org_id, execution_id, payload.measured_impact, user.id)


@router.get("/work/routines")
def routines(user: CurrentUser = Depends(get_current_user)):
    from ..services.routines import ensure_routines
    return {"routines": ensure_routines(user.org_id)}


@router.patch("/work/routines/{routine_key}")
def routine_patch(routine_key: str, body: RoutinePatch, user: CurrentUser = Depends(get_current_user)):
    return update_routine(user.org_id, routine_key, body.model_dump())


@router.post("/work/routines/{routine_key}/run")
def routine_run(routine_key: str, user: CurrentUser = Depends(get_current_user)):
    return run_routine(user.org_id, user.id, routine_key, force=True)


@router.get("/proactivity")
def proactivity(user: CurrentUser = Depends(get_current_user)):
    return proactivity_snapshot(user.org_id)


@router.patch("/proactivity/settings")
def proactivity_settings(body: ProactivitySettingsIn, user: CurrentUser = Depends(get_current_user)):
    update_settings(user.org_id, body.model_dump(exclude_none=True))
    return proactivity_snapshot(user.org_id)


@router.patch("/proactivity/triggers/{trigger_key}")
def proactivity_trigger(trigger_key: str, body: TriggerPatch, user: CurrentUser = Depends(get_current_user)):
    return update_trigger(user.org_id, trigger_key, body.model_dump())


@router.post("/proactivity/evaluate")
def proactivity_evaluate(user: CurrentUser = Depends(get_current_user)):
    return evaluate_triggers(user.org_id, user.id, force=True)


@router.post("/proactivity/brief")
def proactivity_brief(user: CurrentUser = Depends(get_current_user)):
    return preview_brief(user.org_id, user.id)


@router.post("/proactivity/escalations/{escalation_id}/decide")
def proactivity_decide(escalation_id: str, body: EscalationDecisionIn, user: CurrentUser = Depends(get_current_user)):
    return decide_escalation(user.org_id, user.id, escalation_id, body.decision)


@router.get("/connections")
def connections(user: CurrentUser = Depends(get_current_user)):
    return {
        "data_mode": workspace_data_mode(user.org_id),
        "connections": list_engine_connections(user.org_id),
        "note": "Authentication is never simulated. Not-connected providers stay unavailable until authorized.",
    }


@router.post("/connections/import-csv")
def connections_import_csv(body: CsvIn, user: CurrentUser = Depends(get_current_user)):
    return import_csv(user.org_id, user.id, body.filename, body.content, body.kind)


@router.get("/connections/{provider}")
def connection_get(provider: str, user: CurrentUser = Depends(get_current_user)):
    return connection_detail(user.org_id, provider)


@router.post("/connections/{provider}/oauth/start")
def connection_oauth_start(provider: str, adapter: str | None = Query(default=None), user: CurrentUser = Depends(get_current_user)):
    return oauth_start(user.org_id, user.id, provider, adapter)


@router.post("/connections/{provider}/adapter/start")
def connection_adapter_start(provider: str, body: AdapterIn, user: CurrentUser = Depends(get_current_user)):
    return adapter_start(user.org_id, user.id, provider, body.adapter)


@router.get("/connections/{provider}/oauth/callback")
def connection_oauth_callback(
    provider: str,
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    try:
        extra = {k: v for k, v in request.query_params.items() if k in {"realmId", "realm_id"}}
        oauth_callback(provider, code, state, error, extra=extra)
        return RedirectResponse(url=f"/connections?connected={provider}", status_code=302)
    except HTTPException as exc:
        return RedirectResponse(url=f"/connections?oauth_error={exc.detail}", status_code=302)


@router.post("/connections/{provider}/oauth/refresh")
def connection_oauth_refresh(provider: str, user: CurrentUser = Depends(get_current_user)):
    return refresh_oauth(user.org_id, provider)


@router.post("/connections/{provider}/connect-key")
def connection_connect_key(provider: str, body: ApiKeyIn, user: CurrentUser = Depends(get_current_user)):
    extra = {
        "account_sid": body.account_sid,
        "host": body.host,
        "from_number": body.from_number,
        "messaging_service_sid": body.messaging_service_sid,
    }
    return connect_api_key(user.org_id, user.id, provider, body.api_key, extra)


@router.post("/connections/{provider}/permissions")
def connection_permissions(provider: str, body: PermissionsIn, user: CurrentUser = Depends(get_current_user)):
    return update_permissions(user.org_id, provider, body.model_dump())


@router.post("/connections/{provider}/sync")
def connection_sync(provider: str, user: CurrentUser = Depends(get_current_user)):
    return sync_connection(user.org_id, user.id, provider)


@router.post("/connections/{provider}/disconnect")
def connection_disconnect(provider: str, user: CurrentUser = Depends(get_current_user)):
    return disconnect(user.org_id, user.id, provider)


@router.post("/connections/{provider}/webhook")
async def connection_webhook(provider: str, request: Request):
    from ..services.connection_webhooks import ingest_connection_webhook
    return await ingest_connection_webhook(provider, request)


@router.get("/academy/playbooks")
def academy_playbooks(user: CurrentUser = Depends(get_current_user)):
    return {"playbooks": list_playbooks(), "runs": list_runs(user.org_id)}


@router.post("/academy/playbooks/{playbook_id}/run")
def academy_run(playbook_id: str, user: CurrentUser = Depends(get_current_user)):
    result = run_playbook(user.org_id, user.id, playbook_id)
    if result.get("error"):
        raise HTTPException(404, result["error"])
    return result


@router.post("/membership/checkout")
def membership_checkout(body: MembershipCheckoutIn):
    return create_membership_checkout(body.application_id, str(body.email))


@router.get("/membership")
def membership(user: CurrentUser = Depends(get_current_user)):
    return ensure_membership(user.org_id)


@router.post("/membership/onboarding/{index}")
def membership_onboarding(index: int, body: OnboardingToggleIn, user: CurrentUser = Depends(get_current_user)):
    ensure_membership(user.org_id)
    return toggle_onboarding_step(user.org_id, index, body.complete)


@router.post("/membership/agenda")
def membership_agenda(user: CurrentUser = Depends(get_current_user)):
    ensure_membership(user.org_id)
    return prepare_csm_agenda(user.org_id)


@router.post("/membership/profile")
def membership_profile(body: ProfileIn, user: CurrentUser = Depends(get_current_user)):
    ensure_membership(user.org_id)
    return save_company_profile(user.org_id, body.model_dump())


@router.get("/network")
def network(
    revenue_band: str | None = None,
    industry: str | None = None,
    objective: str | None = None,
    user: CurrentUser = Depends(get_current_user),
):
    return network_snapshot(user.org_id, {"revenue_band": revenue_band, "industry": industry, "objective": objective})


@router.post("/network/introductions")
def network_intro(body: IntroIn, user: CurrentUser = Depends(get_current_user)):
    return request_introduction(user.org_id, user.id, body.target_label, body.circle_slug)


@router.post("/network/introductions/{intro_id}")
def network_intro_decide(intro_id: str, body: IntroDecisionIn, user: CurrentUser = Depends(get_current_user)):
    return decide_introduction(user.org_id, intro_id, body.status)


@router.post("/network/events/{event_id}/rsvp")
def network_rsvp(event_id: str, user: CurrentUser = Depends(get_current_user)):
    return toggle_rsvp(user.org_id, user.id, event_id)


@router.get("/memory")
def memory(user: CurrentUser = Depends(get_current_user)):
    refresh_from_operating_data(user.org_id)
    profile = None
    from ..db import q1
    profile = q1("select * from company_profiles where org_id = %s", (user.org_id,))
    return {"facts": list_facts(user.org_id), "profile": profile, "data_mode": workspace_data_mode(user.org_id)}


@router.post("/memory/profile")
def memory_profile(body: ProfileIn, user: CurrentUser = Depends(get_current_user)):
    return save_company_profile(user.org_id, body.model_dump())


@router.post("/diagnostic/analyze")
def diagnostic_analyze(body: AnalyzeIn, user: CurrentUser = Depends(get_current_user)):
    return analyze_url(body.url)
