"""The phone system: dialer sessions, calls, SMS threads.

Modes on one engine, toggled per session:
  power  Mojo-style. Build a queue, burn through it, one-tap dispositions,
         auto-advance to the next contact, live session stats.
  agent  A human agent places one call at a time and logs the outcome.
  ai     The AI cold caller works the queue and files transcripts.

Every completed call logs an activity, stamps last_contacted_at, and DNC is
a hard stop written back to the contact.
"""
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth import CurrentUser, get_current_user
from ..db import q, q1, execute, jsonb, log_activity
from ..services.ai_caller import run_ai_call
from ..services.anthropic_client import complete, ai_available
from ..services.telephony import TwilioConnector, is_mock, mock_inbound_reply

router = APIRouter(prefix="/api", tags=["telephony"])

DISPOSITIONS = [
    "no_answer", "voicemail", "busy", "wrong_number", "not_interested",
    "callback", "interested", "appointment", "dnc", "completed",
]

DEFAULT_SCRIPT = (
    "Hi {first_name}, this is {caller} with {org}. I am calling about your property"
    " in {county}. We buy directly, cash, and cover the costs. Is selling something"
    " you would consider if the number made sense?"
)


class SessionIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    mode: str = Field(default="power", pattern="^(power|agent|ai)$")
    contact_type: Optional[str] = None
    stage: Optional[str] = None
    script: Optional[str] = Field(default=None, max_length=4000)
    limit: int = Field(default=50, ge=1, le=500)


class CompleteCallIn(BaseModel):
    disposition: str
    notes: Optional[str] = Field(default=None, max_length=4000)
    duration_seconds: Optional[int] = Field(default=None, ge=0)


class MessageIn(BaseModel):
    contact_id: str
    body: str = Field(min_length=1, max_length=1600)
    deal_id: Optional[str] = None


class DraftIn(BaseModel):
    contact_id: str
    intent: str = Field(default="follow_up", max_length=200)


# Dialer sessions ---------------------------------------------------------------

@router.get("/dialer/sessions")
def list_sessions(user: CurrentUser = Depends(get_current_user)):
    return q(
        """
        select s.*,
          (select count(*) from calls c where c.session_id = s.id) as total,
          (select count(*) from calls c where c.session_id = s.id and c.status = 'done') as done
        from call_sessions s where s.org_id = %s order by s.started_at desc limit 50
        """,
        (user.org_id,),
    )


@router.post("/dialer/sessions", status_code=201)
def create_session(body: SessionIn, user: CurrentUser = Depends(get_current_user)):
    """Build the queue from contacts with a phone number, DNC excluded,
    coldest last-touch first."""
    sql = """
        select c.id, c.phone,
          (select d.id from deals d where d.primary_contact_id = c.id and d.org_id = c.org_id
             and d.status = 'active' order by d.updated_at desc limit 1) as deal_id
        from contacts c
        where c.org_id = %s and c.phone is not null and c.phone != '' and not c.dnc
    """
    params: list[Any] = [user.org_id]
    if body.contact_type:
        sql += " and c.contact_type = %s"
        params.append(body.contact_type)
    sql += " order by c.last_contacted_at asc nulls first limit %s"
    params.append(body.limit)
    targets = q(sql, params)
    if not targets:
        raise HTTPException(422, "No callable contacts match. Contacts need a phone number and must not be DNC.")
    session = q1(
        "insert into call_sessions (org_id, user_id, mode, name, script) values (%s, %s, %s, %s, %s) returning *",
        (user.org_id, user.id, body.mode, body.name, body.script or DEFAULT_SCRIPT),
    )
    for i, t in enumerate(targets):
        execute(
            "insert into calls (org_id, session_id, contact_id, deal_id, mode, phone, queue_position) values (%s, %s, %s, %s, %s, %s, %s)",
            (user.org_id, session["id"], t["id"], t["deal_id"], body.mode, t["phone"], i),
        )
    log_activity(user.org_id, "automation", f"Dialer session created: {body.name} ({body.mode} mode, {len(targets)} calls queued)", created_by=user.id)
    session["total"] = len(targets)
    return session


@router.get("/dialer/sessions/{session_id}")
def get_session(session_id: str, user: CurrentUser = Depends(get_current_user)):
    session = q1("select * from call_sessions where id = %s and org_id = %s", (session_id, user.org_id))
    if not session:
        raise HTTPException(404, "Session not found")
    session["calls"] = q(
        """
        select cl.*, c.first_name, c.last_name, c.contact_type, c.dnc,
               d.title as deal_title, d.stage as deal_stage
        from calls cl
        join contacts c on c.id = cl.contact_id
        left join deals d on d.id = cl.deal_id
        where cl.session_id = %s and cl.org_id = %s
        order by cl.queue_position
        """,
        (session_id, user.org_id),
    )
    done = [c for c in session["calls"] if c["status"] == "done"]
    reached = [c for c in done if c["disposition"] not in (None, "no_answer", "busy")]
    session["stats"] = {
        "total": len(session["calls"]),
        "done": len(done),
        "reached": len(reached),
        "interested": len([c for c in done if c["disposition"] in ("interested", "appointment")]),
        "by_disposition": {},
    }
    for c in done:
        if c["disposition"]:
            session["stats"]["by_disposition"][c["disposition"]] = session["stats"]["by_disposition"].get(c["disposition"], 0) + 1
    return session


@router.get("/dialer/sessions/{session_id}/next")
def next_call(session_id: str, user: CurrentUser = Depends(get_current_user)):
    """Power mode: the next queued call, marked in progress. In live mode this
    is where the carrier dials; in mock mode the agent dials from their phone
    or works the queue as a preview."""
    call = q1(
        """
        select cl.*, c.first_name, c.last_name, c.contact_type, c.mailing_address, c.email,
               d.title as deal_title, d.stage as deal_stage, d.value as deal_value
        from calls cl
        join contacts c on c.id = cl.contact_id
        left join deals d on d.id = cl.deal_id
        where cl.session_id = %s and cl.org_id = %s and cl.status = 'queued' and not c.dnc
        order by cl.queue_position limit 1
        """,
        (session_id, user.org_id),
    )
    if not call:
        execute("update call_sessions set status = 'complete', ended_at = now() where id = %s and org_id = %s", (session_id, user.org_id))
        return {"done": True}
    dial = TwilioConnector().place_call(call["phone"]) if call["phone"] else {"status": "no_phone"}
    execute(
        "update calls set status = 'in_progress', started_at = now(), provider_sid = %s where id = %s",
        (dial.get("sid"), call["id"]),
    )
    call["dial"] = dial
    call["telephony_mock"] = is_mock()
    return call


@router.post("/dialer/calls/{call_id}/complete")
def complete_call(call_id: str, body: CompleteCallIn, user: CurrentUser = Depends(get_current_user)):
    if body.disposition not in DISPOSITIONS:
        raise HTTPException(422, f"Disposition must be one of {DISPOSITIONS}")
    call = q1("select * from calls where id = %s and org_id = %s", (call_id, user.org_id))
    if not call:
        raise HTTPException(404, "Call not found")
    execute(
        "update calls set status = 'done', disposition = %s, notes = %s, duration_seconds = %s, ended_at = now() where id = %s",
        (body.disposition, body.notes, body.duration_seconds, call_id),
    )
    execute("update contacts set last_contacted_at = now() where id = %s", (call["contact_id"],))
    if body.disposition == "dnc":
        execute("update contacts set dnc = true where id = %s", (call["contact_id"],))
    if body.disposition == "callback":
        contact = q1("select first_name, last_name from contacts where id = %s", (call["contact_id"],))
        execute(
            "insert into tasks (org_id, deal_id, title, due_date, assigned_user_id, source) values (%s, %s, %s, current_date, %s, 'automation')",
            (user.org_id, call.get("deal_id"), f"Callback: {contact['first_name']} {contact['last_name']}", user.id),
        )
    log_activity(
        user.org_id, "call",
        f"Call completed ({body.disposition}){': ' + body.notes[:120] if body.notes else ''}",
        deal_id=call.get("deal_id"), contact_id=call["contact_id"], created_by=user.id,
    )
    return {"ok": True}


@router.post("/dialer/calls/{call_id}/skip")
def skip_call(call_id: str, user: CurrentUser = Depends(get_current_user)):
    if not execute("update calls set status = 'skipped' where id = %s and org_id = %s", (call_id, user.org_id)):
        raise HTTPException(404, "Call not found")
    return {"ok": True}


@router.post("/dialer/sessions/{session_id}/run-ai")
def run_ai_batch(session_id: str, user: CurrentUser = Depends(get_current_user)):
    """AI mode: the cold caller works up to 10 queued calls in one pass and
    files transcript, disposition, and summary on each."""
    session = q1("select * from call_sessions where id = %s and org_id = %s", (session_id, user.org_id))
    if not session:
        raise HTTPException(404, "Session not found")
    queued = q(
        "select * from calls where session_id = %s and org_id = %s and status = 'queued' order by queue_position limit 10",
        (session_id, user.org_id),
    )
    results = []
    for call in queued:
        outcome = run_ai_call(user.org_id, user.id, call, session.get("script"))
        if "error" in outcome:
            return {"processed": len(results), "stopped": outcome["error"], "results": results}
        results.append({"call_id": str(call["id"]), **{k: outcome[k] for k in ("disposition", "summary")}})
    remaining = q1(
        "select count(*) as n from calls where session_id = %s and status = 'queued'", (session_id,),
    )["n"]
    if remaining == 0:
        execute("update call_sessions set status = 'complete', ended_at = now() where id = %s", (session_id,))
    return {"processed": len(results), "remaining": remaining, "results": results}


class QuickCallIn(BaseModel):
    contact_id: str


@router.post("/dialer/quick-call", status_code=201)
def quick_call(body: QuickCallIn, user: CurrentUser = Depends(get_current_user)):
    """One-off outbound call to a contact, started from anywhere (the Messages
    thread, a contact row, a deal). Wraps a single-call agent session so the
    disposition flow, logging, and DNC rules are identical to the dialer."""
    contact = q1("select * from contacts where id = %s and org_id = %s", (body.contact_id, user.org_id))
    if not contact:
        raise HTTPException(404, "Contact not found")
    if contact.get("dnc"):
        raise HTTPException(422, "Contact is on the do-not-call list.")
    if not contact.get("phone"):
        raise HTTPException(422, "Contact has no phone number.")
    deal = q1(
        "select id from deals where primary_contact_id = %s and org_id = %s and status = 'active' order by updated_at desc limit 1",
        (body.contact_id, user.org_id),
    )
    session = q1(
        "insert into call_sessions (org_id, user_id, mode, name, script) values (%s, %s, 'agent', %s, %s) returning id",
        (user.org_id, user.id, f"Quick call: {contact['first_name']} {contact['last_name']}", DEFAULT_SCRIPT),
    )
    call = q1(
        "insert into calls (org_id, session_id, contact_id, deal_id, mode, phone, status, queue_position, started_at) values (%s, %s, %s, %s, 'agent', %s, 'in_progress', 0, now()) returning *",
        (user.org_id, session["id"], contact["id"], deal["id"] if deal else None, contact["phone"]),
    )
    dial = TwilioConnector().place_call(contact["phone"])
    execute("update calls set provider_sid = %s where id = %s", (dial.get("sid"), call["id"]))
    return {"call": call, "dial": dial, "telephony_mock": is_mock(),
            "contact": {k: contact[k] for k in ("id", "first_name", "last_name", "phone")}}


# Messages ----------------------------------------------------------------------

@router.get("/messages/threads")
def threads(user: CurrentUser = Depends(get_current_user)):
    return q(
        """
        select c.id as contact_id, c.first_name, c.last_name, c.phone, c.contact_type, c.dnc,
               m.body as last_body, m.direction as last_direction, m.created_at as last_at,
               (select count(*) from messages m2 where m2.contact_id = c.id) as message_count
        from contacts c
        join lateral (
          select body, direction, created_at from messages
          where contact_id = c.id order by created_at desc limit 1
        ) m on true
        where c.org_id = %s
        order by m.created_at desc limit 100
        """,
        (user.org_id,),
    )


@router.get("/messages/thread/{contact_id}")
def thread(contact_id: str, user: CurrentUser = Depends(get_current_user)):
    contact = q1("select id, first_name, last_name, phone, contact_type, dnc from contacts where id = %s and org_id = %s", (contact_id, user.org_id))
    if not contact:
        raise HTTPException(404, "Contact not found")
    return {
        "contact": contact,
        "messages": q(
            "select * from messages where contact_id = %s and org_id = %s order by created_at limit 500",
            (contact_id, user.org_id),
        ),
    }


@router.post("/messages", status_code=201)
def send_message(body: MessageIn, user: CurrentUser = Depends(get_current_user)):
    contact = q1("select * from contacts where id = %s and org_id = %s", (body.contact_id, user.org_id))
    if not contact:
        raise HTTPException(404, "Contact not found")
    if contact.get("dnc"):
        raise HTTPException(422, "Contact is on the do-not-contact list. The system will not text them.")
    if not contact.get("phone"):
        raise HTTPException(422, "Contact has no phone number.")
    result = TwilioConnector().send_sms(contact["phone"], body.body)
    msg = q1(
        "insert into messages (org_id, contact_id, deal_id, direction, body, status, provider_sid, created_by) values (%s, %s, %s, 'outbound', %s, %s, %s, %s) returning *",
        (user.org_id, body.contact_id, body.deal_id, body.body, result["status"], result["sid"], user.id),
    )
    execute("update contacts set last_contacted_at = now() where id = %s", (body.contact_id,))
    log_activity(user.org_id, "sms", f"Text sent: {body.body[:100]}", deal_id=body.deal_id, contact_id=body.contact_id, created_by=user.id)
    # Mock carriage simulates some replies so the thread loop is exercisable.
    if is_mock():
        reply = mock_inbound_reply(contact.get("first_name") or "there", body.body)
        if reply:
            execute(
                "insert into messages (org_id, contact_id, deal_id, direction, body, status) values (%s, %s, %s, 'inbound', %s, 'received')",
                (user.org_id, body.contact_id, body.deal_id, reply),
            )
            log_activity(user.org_id, "sms", f"Reply received: {reply[:100]}", deal_id=body.deal_id, contact_id=body.contact_id)
    return {"message": msg, "mock": is_mock()}


@router.post("/messages/draft")
def draft_message(body: DraftIn, user: CurrentUser = Depends(get_current_user)):
    contact = q1("select * from contacts where id = %s and org_id = %s", (body.contact_id, user.org_id))
    if not contact:
        raise HTTPException(404, "Contact not found")
    first = contact.get("first_name") or "there"
    fallback = (
        f"Hi {first}, following up from DealFlow. Still open to a straightforward cash offer"
        " if the number works? Happy to send it in writing. Reply STOP to opt out."
    )
    if not ai_available():
        return {"draft": fallback}
    last_msgs = q(
        "select direction, body from messages where contact_id = %s order by created_at desc limit 6",
        (body.contact_id,),
    )
    result = complete(
        user.org_id, user.id,
        system=(
            "Draft one SMS for a real estate operator. Under 300 characters. Calm, direct, no hype, "
            "no em dashes. Always include an opt-out. Output only the message."
        ),
        messages=[{"role": "user", "content": f"Contact: {first}, type {contact.get('contact_type')}. Intent: {body.intent}. Recent thread: {[dict(m) for m in last_msgs]}"}],
        tier="drafting",
        max_tokens=200,
    )
    return {"draft": result["text"] or fallback}
