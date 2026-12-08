"""Documents and templates. One-click generation from any deal, PDF render,
user template upload feeding the knowledge layer."""
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from ..auth import CurrentUser, get_current_user
from ..db import q, q1, execute
from ..schemas import GenerateDocIn, TemplateUploadIn
from ..services.documents import generate_document, render_pdf
from ..services.knowledge import add_item

router = APIRouter(prefix="/api", tags=["documents"])


@router.get("/templates")
def list_templates(user: CurrentUser = Depends(get_current_user)):
    return q(
        """
        select id, org_id, role_key, doc_type, title, created_at from document_templates
        where org_id is null or org_id = %s order by org_id nulls first, role_key, title
        """,
        (user.org_id,),
    )


@router.get("/templates/{template_id}")
def get_template(template_id: str, user: CurrentUser = Depends(get_current_user)):
    t = q1(
        "select * from document_templates where id = %s and (org_id is null or org_id = %s)",
        (template_id, user.org_id),
    )
    if not t:
        raise HTTPException(404, "Template not found")
    return t


@router.post("/templates", status_code=201)
def upload_template(body: TemplateUploadIn, user: CurrentUser = Depends(get_current_user)):
    t = q1(
        "insert into document_templates (org_id, role_key, doc_type, title, body_template) values (%s, %s, %s, %s, %s) returning *",
        (user.org_id, body.role_key or user.role_key, body.doc_type, body.title, body.body_template),
    )
    # Uploaded templates feed the knowledge layer.
    add_item(user.org_id, "document", f"User template: {body.title}. {body.body_template[:2000]}", source_ref=f"template:{t['id']}")
    return t


@router.post("/documents/generate", status_code=201)
def generate(body: GenerateDocIn, user: CurrentUser = Depends(get_current_user)):
    template = None
    if body.template_id:
        template = q1(
            "select * from document_templates where id = %s and (org_id is null or org_id = %s)",
            (body.template_id, user.org_id),
        )
    elif body.template_key:
        template = q1(
            "select * from document_templates where doc_type = %s and (org_id is null or org_id = %s) order by org_id nulls last limit 1",
            (body.template_key, user.org_id),
        )
    if not template:
        raise HTTPException(404, "Template not found")
    if not q1("select id from deals where id = %s and org_id = %s", (body.deal_id, user.org_id)):
        raise HTTPException(404, "Deal not found")
    return generate_document(user.org_id, body.deal_id, template, created_by=user.id)


@router.get("/documents/{document_id}")
def get_document(document_id: str, user: CurrentUser = Depends(get_current_user)):
    doc = q1("select * from documents where id = %s and org_id = %s", (document_id, user.org_id))
    if not doc:
        raise HTTPException(404, "Document not found")
    return doc


@router.get("/documents/{document_id}/pdf")
def document_pdf(document_id: str, user: CurrentUser = Depends(get_current_user)):
    doc = q1("select * from documents where id = %s and org_id = %s", (document_id, user.org_id))
    if not doc:
        raise HTTPException(404, "Document not found")
    pdf = render_pdf(doc["title"], doc.get("body") or "")
    title = doc["title"][:60]
    ascii_title = re.sub(r"[^a-zA-Z0-9 ._-]", "_", title).strip(" ._") or "dealflow-document"
    encoded_filename = quote(f"{title}.pdf", safe="")
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"""attachment; filename="{ascii_title}.pdf"; filename*=UTF-8''{encoded_filename}"""},
    )


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: str, user: CurrentUser = Depends(get_current_user)):
    if not execute("delete from documents where id = %s and org_id = %s", (document_id, user.org_id)):
        raise HTTPException(404, "Document not found")
