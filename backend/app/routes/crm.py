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


@router.post("/contacts/import")
async def import_contacts(request: __import__("fastapi").Request, user: CurrentUser = Depends(get_current_user)):
    """CSV list import: the front door for skip-traced lists headed to the
    dialer and texting. Flexible header matching (first name / firstname /
    first, phone / phone1 / mobile, etc). Dedupes by phone within the org.
    Body: raw CSV text or multipart file field named 'file'."""
    import csv
    import io as _io
    import re as _re

    content_type = request.headers.get("content-type", "")
    if "multipart" in content_type:
        form = await request.form()
        upload = form.get("file")
        if upload is None:
            raise HTTPException(422, "Attach the CSV as a form field named file")
        raw = (await upload.read()).decode("utf-8", "replace")
        default_type = str(form.get("contact_type") or "seller")
    else:
        raw = (await request.body()).decode("utf-8", "replace")
        default_type = request.query_params.get("contact_type", "seller")
    if default_type not in CONTACT_TYPES:
        raise HTTPException(422, "Unknown contact type")
    if len(raw) > 5_000_000:
        raise HTTPException(422, "File too large. 5 MB per import.")

    def norm(h: str) -> str:
        return _re.sub(r"[^a-z0-9]", "", h.lower())

    ALIASES = {
        "first_name": {"firstname", "first", "ownerfirstname", "fname"},
        "last_name": {"lastname", "last", "ownerlastname", "lname", "surname"},
        "phone": {"phone", "phone1", "phonenumber", "mobile", "cell", "mobilephone", "cellphone", "wirelessphone1", "phone1number"},
        "email": {"email", "emailaddress", "email1"},
        "mailing_address": {"mailingaddress", "mailaddress", "owneraddress", "address", "propertyaddress", "mailingstreet"},
    }

    reader = csv.reader(_io.StringIO(raw))
    rows = list(reader)
    if len(rows) < 2:
        raise HTTPException(422, "CSV needs a header row and at least one data row")
    header = [norm(h) for h in rows[0]]
    colmap: dict[str, int] = {}
    for field, aliases in ALIASES.items():
        for i, h in enumerate(header):
            if h == norm(field) or h in aliases:
                colmap[field] = i
                break
    if "phone" not in colmap and "email" not in colmap:
        raise HTTPException(422, f"Could not find a phone or email column. Headers seen: {rows[0][:12]}")

    existing_phones = {
        _re.sub(r"\D", "", r["phone"] or "")[-10:]
        for r in q("select phone from contacts where org_id = %s and phone is not null", (user.org_id,))
    }
    created = skipped = 0
    for row in rows[1:5001]:
        def val(f: str) -> str:
            i = colmap.get(f)
            return row[i].strip() if i is not None and i < len(row) else ""
        phone = val("phone")
        digits = _re.sub(r"\D", "", phone)[-10:]
        if digits and digits in existing_phones:
            skipped += 1
            continue
        if not phone and not val("email"):
            skipped += 1
            continue
        execute(
            "insert into contacts (org_id, first_name, last_name, phone, email, mailing_address, contact_type) values (%s, %s, %s, %s, %s, %s, %s)",
            (user.org_id, val("first_name")[:100], val("last_name")[:100], phone[:40] or None,
             val("email")[:200] or None, val("mailing_address")[:400] or None, default_type),
        )
        if digits:
            existing_phones.add(digits)
        created += 1
    log_activity(user.org_id, "automation", f"List imported: {created} contacts created, {skipped} skipped as duplicates or empty", created_by=user.id)
    return {"created": created, "skipped": skipped}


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
