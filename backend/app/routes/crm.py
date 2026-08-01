"""Contacts, tasks, notes, activities."""
from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import CurrentUser, get_current_user
from ..db import q, q1, execute, jsonb, log_activity
from ..schemas import (
    ContactIn, ContactUpdate, TaskIn, TaskUpdateIn, NoteIn, ActivityIn,
    CONTACT_TYPES,
)

router = APIRouter(prefix="/api", tags=["crm"])


# Contacts ---------------------------------------------------------------------

@router.get("/contacts")
def list_contacts(
    user: CurrentUser = Depends(get_current_user),
    contact_type: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=500, le=2000),
):
    sql = "select * from contacts where org_id = %s"
    params: list = [user.org_id]
    if contact_type:
        if contact_type not in CONTACT_TYPES:
            raise HTTPException(422, "Unknown contact type")
        sql += " and contact_type = %s"
        params.append(contact_type)
    if search:
        sql += " and (first_name ilike %s or last_name ilike %s or email ilike %s)"
        like = f"%{search}%"
        params += [like, like, like]
    sql += " order by created_at desc limit %s"
    params.append(limit)
    return q(sql, params)


@router.post("/contacts", status_code=201)
def create_contact(body: ContactIn, user: CurrentUser = Depends(get_current_user)):
    if body.contact_type not in CONTACT_TYPES:
        raise HTTPException(422, "Unknown contact type")
    return q1(
        """
        insert into contacts (org_id, first_name, last_name, phone, email, mailing_address, contact_type, buy_criteria)
        values (%s, %s, %s, %s, %s, %s, %s, %s) returning *
        """,
        (user.org_id, body.first_name, body.last_name, body.phone, body.email,
         body.mailing_address, body.contact_type, jsonb(body.buy_criteria)),
    )


@router.get("/contacts/{contact_id}")
def get_contact(contact_id: str, user: CurrentUser = Depends(get_current_user)):
    contact = q1("select * from contacts where id = %s and org_id = %s", (contact_id, user.org_id))
    if not contact:
        raise HTTPException(404, "Contact not found")
    contact["deals"] = q(
        "select id, title, stage, value from deals where primary_contact_id = %s and org_id = %s",
        (contact_id, user.org_id),
    )
    contact["activities"] = q(
        "select * from activities where contact_id = %s and org_id = %s order by created_at desc limit 50",
        (contact_id, user.org_id),
    )
    contact["notes"] = q(
        "select * from notes where contact_id = %s and org_id = %s order by created_at desc limit 50",
        (contact_id, user.org_id),
    )
    return contact


@router.patch("/contacts/{contact_id}")
def update_contact(contact_id: str, body: ContactUpdate, user: CurrentUser = Depends(get_current_user)):
    data = body.model_dump(exclude_unset=True)
    if "contact_type" in data and data["contact_type"] not in CONTACT_TYPES:
        raise HTTPException(422, "Unknown contact type")
    if not data:
        raise HTTPException(422, "Nothing to update")
    sets = ", ".join(f"{k} = %s" for k in data)
    vals = [jsonb(v) if isinstance(v, (dict, list)) else v for v in data.values()]
    row = q1(
        f"update contacts set {sets} where id = %s and org_id = %s returning *",
        vals + [contact_id, user.org_id],
    )
    if not row:
        raise HTTPException(404, "Contact not found")
    return row


@router.delete("/contacts/{contact_id}", status_code=204)
def delete_contact(contact_id: str, user: CurrentUser = Depends(get_current_user)):
    if not execute("delete from contacts where id = %s and org_id = %s", (contact_id, user.org_id)):
        raise HTTPException(404, "Contact not found")


# Tasks ------------------------------------------------------------------------

@router.get("/tasks")
def list_tasks(
    user: CurrentUser = Depends(get_current_user),
    done: bool | None = Query(default=None),
    due: str | None = Query(default=None, pattern="^(today|overdue|week)$"),
):
    sql = """
        select t.*, d.title as deal_title from tasks t
        left join deals d on d.id = t.deal_id
        where t.org_id = %s
    """
    params: list = [user.org_id]
    if done is not None:
        sql += " and t.done = %s"
        params.append(done)
    if due == "today":
        sql += " and t.due_date = current_date"
    elif due == "overdue":
        sql += " and t.due_date < current_date and not t.done"
    elif due == "week":
        sql += " and t.due_date <= current_date + 7"
    sql += " order by t.done, t.due_date nulls last limit 500"
    return q(sql, params)


@router.post("/tasks", status_code=201)
def create_task(body: TaskIn, user: CurrentUser = Depends(get_current_user)):
    if body.deal_id and not q1("select id from deals where id = %s and org_id = %s", (body.deal_id, user.org_id)):
        raise HTTPException(404, "Deal not found")
    return q1(
        "insert into tasks (org_id, deal_id, title, due_date, assigned_user_id, source) values (%s, %s, %s, %s, %s, 'user') returning *",
        (user.org_id, body.deal_id, body.title, body.due_date, body.assigned_user_id or user.id),
    )


@router.patch("/tasks/{task_id}")
def update_task(task_id: str, body: TaskUpdateIn, user: CurrentUser = Depends(get_current_user)):
    data = body.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(422, "Nothing to update")
    sets = ", ".join(f"{k} = %s" for k in data)
    row = q1(
        f"update tasks set {sets} where id = %s and org_id = %s returning *",
        list(data.values()) + [task_id, user.org_id],
    )
    if not row:
        raise HTTPException(404, "Task not found")
    return row


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: str, user: CurrentUser = Depends(get_current_user)):
    if not execute("delete from tasks where id = %s and org_id = %s", (task_id, user.org_id)):
        raise HTTPException(404, "Task not found")


# Notes ------------------------------------------------------------------------

@router.post("/notes", status_code=201)
def create_note(body: NoteIn, user: CurrentUser = Depends(get_current_user)):
    return q1(
        "insert into notes (org_id, deal_id, contact_id, body, created_by) values (%s, %s, %s, %s, %s) returning *",
        (user.org_id, body.deal_id, body.contact_id, body.body, user.id),
    )


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: str, user: CurrentUser = Depends(get_current_user)):
    if not execute("delete from notes where id = %s and org_id = %s", (note_id, user.org_id)):
        raise HTTPException(404, "Note not found")


# Activities -------------------------------------------------------------------

@router.get("/activities")
def list_activities(user: CurrentUser = Depends(get_current_user), limit: int = Query(default=100, le=500)):
    return q(
        """
        select a.*, d.title as deal_title from activities a
        left join deals d on d.id = a.deal_id
        where a.org_id = %s order by a.created_at desc limit %s
        """,
        (user.org_id, limit),
    )


@router.post("/activities", status_code=201)
def create_activity(body: ActivityIn, user: CurrentUser = Depends(get_current_user)):
    valid = ["call", "sms", "email", "mail", "meeting", "note"]
    if body.type not in valid:
        raise HTTPException(422, f"Type must be one of {valid}")
    row = q1(
        "insert into activities (org_id, deal_id, contact_id, type, summary, created_by) values (%s, %s, %s, %s, %s, %s) returning *",
        (user.org_id, body.deal_id, body.contact_id, body.type, body.summary, user.id),
    )
    if body.contact_id:
        execute(
            "update contacts set last_contacted_at = now() where id = %s and org_id = %s",
            (body.contact_id, user.org_id),
        )
    if body.deal_id:
        execute("update deals set updated_at = now() where id = %s and org_id = %s", (body.deal_id, user.org_id))
    return row
