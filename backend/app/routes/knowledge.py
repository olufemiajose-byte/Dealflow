"""The knowledge layer API: upload, search, corrections."""
from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import CurrentUser, get_current_user
from ..db import q, execute
from ..schemas import KnowledgeUploadIn
from ..services.knowledge import add_item, search

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])

KINDS = ["transcript", "document", "lesson", "correction", "sop", "criteria"]


@router.get("")
def list_items(user: CurrentUser = Depends(get_current_user), kind: str | None = Query(default=None)):
    sql = "select id, kind, left(content, 400) as preview, source_ref, created_at from knowledge_items where org_id = %s"
    params: list = [user.org_id]
    if kind:
        if kind not in KINDS:
            raise HTTPException(422, "Unknown kind")
        sql += " and kind = %s"
        params.append(kind)
    sql += " order by created_at desc limit 200"
    return q(sql, params)


@router.post("", status_code=201)
def upload(body: KnowledgeUploadIn, user: CurrentUser = Depends(get_current_user)):
    if body.kind not in KINDS:
        raise HTTPException(422, "Unknown kind")
    return add_item(user.org_id, body.kind, body.content, body.source_ref)


@router.get("/search")
def search_items(user: CurrentUser = Depends(get_current_user), query: str = Query(min_length=1, max_length=300)):
    return search(user.org_id, query)


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: str, user: CurrentUser = Depends(get_current_user)):
    if not execute("delete from knowledge_items where id = %s and org_id = %s", (item_id, user.org_id)):
        raise HTTPException(404, "Item not found")
