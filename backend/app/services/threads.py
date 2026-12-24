"""Persisted Intelligence threads and workspace attachments."""
from __future__ import annotations

from fastapi import HTTPException

from ..db import execute, jsonb, q, q1


def list_threads(org_id: str, user_id: str) -> list[dict]:
    return q(
        """
        select * from chat_threads where org_id = %s and user_id = %s
        order by updated_at desc limit 40
        """,
        (org_id, user_id),
    )


def create_thread(org_id: str, user_id: str, title: str = "Intelligence thread") -> dict:
    return q1(
        "insert into chat_threads (org_id, user_id, title) values (%s, %s, %s) returning *",
        (org_id, user_id, title[:160] or "Intelligence thread"),
    )


def get_thread(org_id: str, user_id: str, thread_id: str) -> dict:
    thread = q1(
        "select * from chat_threads where id = %s and org_id = %s and user_id = %s",
        (thread_id, org_id, user_id),
    )
    if not thread:
        raise HTTPException(404, "Thread not found")
    thread["messages"] = q(
        "select * from chat_thread_messages where thread_id = %s and org_id = %s order by created_at",
        (thread_id, org_id),
    )
    thread["attachments"] = q(
        "select id, filename, content_type, created_at from workspace_attachments where thread_id = %s and org_id = %s",
        (thread_id, org_id),
    )
    return thread


def append_message(org_id: str, thread_id: str, role: str, content: str, provenance: dict | None = None) -> dict:
    row = q1(
        """
        insert into chat_thread_messages (org_id, thread_id, role, content, provenance)
        values (%s, %s, %s, %s, %s) returning *
        """,
        (org_id, thread_id, role, content, jsonb(provenance or {})),
    )
    execute("update chat_threads set updated_at = now() where id = %s and org_id = %s", (thread_id, org_id))
    return row


def save_attachment(org_id: str, user_id: str, filename: str, content: str, thread_id: str | None = None, content_type: str | None = None) -> dict:
    return q1(
        """
        insert into workspace_attachments (org_id, user_id, thread_id, filename, content_type, parsed_text)
        values (%s, %s, %s, %s, %s, %s) returning id, filename, content_type, created_at
        """,
        (org_id, user_id, thread_id, filename, content_type, content[:20000]),
    )
