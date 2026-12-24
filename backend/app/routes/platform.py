"""Signed-in platform APIs: intelligence, work, connections, academy, membership, network."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth import CurrentUser, get_current_user
from ..services.academy import list_playbooks, list_runs, run_playbook
from ..services.connectors import list_connections, sync_registry, workspace_data_mode
from ..services.execution import decide_approval, list_work, verify_execution
from ..services.investigation import get_investigation, latest_finding, list_investigations, run_investigation
from ..services.memory import list_facts, refresh_from_operating_data
from ..services.membership import ensure_membership, network_snapshot
from ..services.routing import route_capability

router = APIRouter(prefix="/api", tags=["platform"])


class InvestigateIn(BaseModel):
    prompt: str = Field(default="", max_length=4000)
    capability: str | None = None


class DecisionIn(BaseModel):
    decision: str


@router.get("/intelligence/home")
def intelligence_home(user: CurrentUser = Depends(get_current_user)):
    sync_registry(user.org_id)
    refresh_from_operating_data(user.org_id)
    facts = list_facts(user.org_id)
    stalled_now = next((f["fact_value"].get("value") for f in facts if f["fact_key"] == "stalled_deal_count"), None)
    sample_finding = next((f for f in facts if f["fact_key"] == "sample_funnel_finding"), None)
    finding = latest_finding(user.org_id)
    stale = True
    if finding and sample_finding:
        stale = finding.get("binding_constraint") != "mobile_funnel_dropoff"
    elif finding:
        evidence = finding.get("evidence") or []
        recorded = next((e.get("stalled_deals") for e in evidence if isinstance(e, dict) and "stalled_deals" in e), None)
        stale = recorded != stalled_now
    if not finding or stale:
        finding = run_investigation(user.org_id, user.id, prompt="binding constraint", trigger="home")
    else:
        finding = get_investigation(user.org_id, str(finding["id"]))
    return {
        "data_mode": workspace_data_mode(user.org_id),
        "finding": finding,
        "facts": facts,
        "connections": list_connections(user.org_id),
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


@router.get("/work")
def work(user: CurrentUser = Depends(get_current_user)):
    return list_work(user.org_id)


@router.post("/work/approvals/{approval_id}")
def approval_decide(approval_id: str, body: DecisionIn, user: CurrentUser = Depends(get_current_user)):
    return decide_approval(user, approval_id, body.decision)


@router.post("/work/executions/{execution_id}/verify")
def execution_verify(execution_id: str, user: CurrentUser = Depends(get_current_user)):
    return verify_execution(user.org_id, execution_id)


@router.get("/connections")
def connections(user: CurrentUser = Depends(get_current_user)):
    sync_registry(user.org_id)
    return {
        "data_mode": workspace_data_mode(user.org_id),
        "connections": list_connections(user.org_id),
        "note": "Authentication is never simulated. Not-connected providers stay unavailable until authorized.",
    }


@router.get("/academy/playbooks")
def academy_playbooks(user: CurrentUser = Depends(get_current_user)):
    return {"playbooks": list_playbooks(), "runs": list_runs(user.org_id)}


@router.post("/academy/playbooks/{playbook_id}/run")
def academy_run(playbook_id: str, user: CurrentUser = Depends(get_current_user)):
    result = run_playbook(user.org_id, user.id, playbook_id)
    if result.get("error"):
        raise HTTPException(404, result["error"])
    return result


@router.get("/membership")
def membership(user: CurrentUser = Depends(get_current_user)):
    sync_registry(user.org_id)
    return ensure_membership(user.org_id)


@router.get("/network")
def network(user: CurrentUser = Depends(get_current_user)):
    return network_snapshot(user.org_id)


@router.get("/memory")
def memory(user: CurrentUser = Depends(get_current_user)):
    refresh_from_operating_data(user.org_id)
    return {"facts": list_facts(user.org_id), "data_mode": workspace_data_mode(user.org_id)}
