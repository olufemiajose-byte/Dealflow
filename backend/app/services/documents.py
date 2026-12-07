"""Document generation. Contracts live inside the pillars, matched to role.

Templates carry merge fields drawn from deal, property, and contact records:
{{deal.title}}, {{property.address}}, {{contact.first_name}}, {{owner.full_name}},
{{org.name}}, {{today}}, and any other column on those records. One-click
generate from any deal, saved to documents, rendered to PDF on download.
"""
import io
import re
from datetime import date
from pathlib import Path

from fpdf import FPDF

from ..db import q1, execute, log_activity

MERGE_RE = re.compile(r"\{\{\s*([a-z_]+)\.([a-z_]+)\s*\}\}|\{\{\s*(today)\s*\}\}")


def merge_context(org_id: str, deal_id: str) -> dict:
    deal = q1("select * from deals where id = %s and org_id = %s", (deal_id, org_id)) or {}
    prop = {}
    contact = {}
    owner = {}
    if deal.get("property_id"):
        prop = q1("select * from properties where id = %s and org_id = %s", (deal["property_id"], org_id)) or {}
    if deal.get("primary_contact_id"):
        contact = q1("select * from contacts where id = %s and org_id = %s", (deal["primary_contact_id"], org_id)) or {}
    if deal.get("owner_user_id"):
        owner = q1("select full_name, email from users where id = %s", (deal["owner_user_id"],)) or {}
    org = q1("select name from organizations where id = %s", (org_id,)) or {}
    return {"deal": deal, "property": prop, "contact": contact, "owner": owner, "org": org}


def render_template(body_template: str, ctx: dict) -> str:
    def sub(m: re.Match) -> str:
        if m.group(3) == "today":
            return date.today().strftime("%B %d, %Y")
        entity, field = m.group(1), m.group(2)
        value = (ctx.get(entity) or {}).get(field)
        return str(value) if value not in (None, "") else "____________"
    return MERGE_RE.sub(sub, body_template)


def generate_document(org_id: str, deal_id: str, template: dict, created_by: str | None = None) -> dict:
    ctx = merge_context(org_id, deal_id)
    body = render_template(template["body_template"], ctx)
    doc = q1(
        """
        insert into documents (org_id, deal_id, doc_type, title, body, generated, template_key)
        values (%s, %s, %s, %s, %s, true, %s) returning *
        """,
        (org_id, deal_id, template["doc_type"], template["title"], body, template.get("id") and str(template["id"]) or template.get("key")),
    )
    log_activity(org_id, "automation", f"Document generated: {template['title']}", deal_id=deal_id, created_by=created_by)
    return doc


def attach_transaction_checklist(org_id: str, deal: dict, role_key: str) -> None:
    """Role-specific transaction checklist auto-attached at Contract stage."""
    template = q1(
        """
        select * from document_templates
        where role_key = %s and doc_type = 'transaction_checklist'
          and (org_id is null or org_id = %s)
        order by org_id nulls last limit 1
        """,
        (role_key, org_id),
    )
    if not template:
        return
    existing = q1(
        "select id from documents where deal_id = %s and doc_type = 'transaction_checklist'",
        (deal["id"],),
    )
    if existing:
        return
    generate_document(org_id, deal["id"], template)


# PDF rendering ----------------------------------------------------------------

PDF_FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"


def render_pdf(title: str, body: str) -> bytes:
    pdf = FPDF(format="Letter")
    pdf.add_font("DejaVu Sans", fname=PDF_FONTS / "DejaVuSans.ttf")
    pdf.add_font("DejaVu Sans", style="B", fname=PDF_FONTS / "DejaVuSans-Bold.ttf")
    pdf.set_auto_page_break(auto=True, margin=22)
    pdf.add_page()
    pdf.set_margins(22, 22, 22)
    pdf.set_font("DejaVu Sans", "B", 15)
    pdf.multi_cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    for raw_line in body.splitlines():
        line = raw_line.rstrip()
        if not line:
            pdf.ln(3)
            continue
        if line.startswith("# "):
            pdf.set_font("DejaVu Sans", "B", 13)
            pdf.multi_cell(0, 7, line[2:], new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        elif line.startswith("## "):
            pdf.set_font("DejaVu Sans", "B", 11)
            pdf.multi_cell(0, 6, line[3:], new_x="LMARGIN", new_y="NEXT")
        elif line.startswith("- [ ] ") or line.startswith("- "):
            pdf.set_font("DejaVu Sans", "", 10)
            text = line[6:] if line.startswith("- [ ] ") else line[2:]
            bullet = "[  ]  " if line.startswith("- [ ] ") else "•  "
            pdf.multi_cell(0, 5.5, bullet + text, new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.set_font("DejaVu Sans", "", 10)
            pdf.multi_cell(0, 5.5, line, new_x="LMARGIN", new_y="NEXT")
    out = pdf.output()
    return bytes(out)
