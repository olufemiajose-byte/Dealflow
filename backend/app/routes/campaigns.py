"""Marketing campaigns. Structure and AI-generated pieces; external sending
is a later integration (Twilio and Lob slots exist)."""
from fastapi import APIRouter, Depends, HTTPException

from ..auth import CurrentUser, get_current_user
from ..db import q, q1, execute, jsonb, log_activity
from ..schemas import CampaignIn, CampaignPiecesIn
from ..services.outreach import build_pieces, ARCHETYPES

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])


@router.get("")
def list_campaigns(user: CurrentUser = Depends(get_current_user)):
    return q("select * from campaigns where org_id = %s order by created_at desc limit 200", (user.org_id,))


@router.get("/archetypes")
def list_archetypes():
    return {k: v["label"] for k, v in ARCHETYPES.items()}


@router.post("", status_code=201)
def create_campaign(body: CampaignIn, user: CurrentUser = Depends(get_current_user)):
    if body.channel not in ("sms", "mail", "email"):
        raise HTTPException(422, "Channel must be sms, mail, or email")
    return q1(
        "insert into campaigns (org_id, channel, name, status, stats) values (%s, %s, %s, %s, %s) returning *",
        (user.org_id, body.channel, body.name, body.status, jsonb(body.stats)),
    )


@router.post("/{campaign_id}/pieces")
def generate_pieces(campaign_id: str, body: CampaignPiecesIn, user: CurrentUser = Depends(get_current_user)):
    campaign = q1("select * from campaigns where id = %s and org_id = %s", (campaign_id, user.org_id))
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    if body.archetype not in ARCHETYPES:
        raise HTTPException(422, "Unknown archetype")
    org = q1("select name from organizations where id = %s", (user.org_id,))
    pieces = build_pieces(
        org_name=org["name"], sender_name=user.full_name,
        archetype=body.archetype, county=body.county, state=body.state,
        piece_types=body.piece_types,
    )
    row = q1(
        "update campaigns set pieces = %s where id = %s and org_id = %s returning *",
        (jsonb(pieces), campaign_id, user.org_id),
    )
    log_activity(user.org_id, "automation", f"Campaign pieces generated: {campaign['name']} ({body.archetype})", created_by=user.id)
    return row


@router.patch("/{campaign_id}")
def update_campaign(campaign_id: str, body: CampaignIn, user: CurrentUser = Depends(get_current_user)):
    row = q1(
        "update campaigns set name = %s, channel = %s, status = %s, stats = %s where id = %s and org_id = %s returning *",
        (body.name, body.channel, body.status, jsonb(body.stats), campaign_id, user.org_id),
    )
    if not row:
        raise HTTPException(404, "Campaign not found")
    return row


@router.delete("/{campaign_id}", status_code=204)
def delete_campaign(campaign_id: str, user: CurrentUser = Depends(get_current_user)):
    if not execute("delete from campaigns where id = %s and org_id = %s", (campaign_id, user.org_id)):
        raise HTTPException(404, "Campaign not found")
