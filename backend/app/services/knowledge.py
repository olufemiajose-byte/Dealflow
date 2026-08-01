"""The AI knowledge layer. Institutional memory per account.

Fed by the onboarding transcript, uploaded documents, deal outcomes (every
closed_won and closed_lost writes a structured lesson), and user corrections
to AI output. The COO retrieves from this store on every briefing and chat
turn. Retrieval floor is Postgres full-text search; a pgvector column exists
for an embedding provider when one is wired.
"""
import json

from ..db import q, q1, execute, log_activity


def add_item(org_id: str, kind: str, content: str, source_ref: str | None = None) -> dict:
    return q1(
        "insert into knowledge_items (org_id, kind, content, source_ref) values (%s, %s, %s, %s) returning id, kind, source_ref, created_at",
        (org_id, kind, content, source_ref),
    )


def write_deal_lesson(org_id: str, deal: dict, outcome_stage: str) -> None:
    """A structured lesson from every closed deal. This is how the account's
    memory compounds."""
    activities = q(
        "select type, summary, created_at from activities where deal_id = %s order by created_at limit 50",
        (deal["id"],),
    )
    lesson = {
        "outcome": "won" if outcome_stage == "closed_won" else "lost",
        "deal_title": deal.get("title"),
        "role_context": deal.get("role_context"),
        "value": float(deal["value"]) if deal.get("value") else None,
        "source_channel": deal.get("source_channel"),
        "final_score": deal.get("score"),
        "final_probability": float(deal.get("probability") or 0),
        "days_in_pipeline": None,
        "activity_count": len(activities),
        "stage_path": [a["summary"] for a in activities if a["type"] == "stage_change"],
    }
    content = (
        f"Deal lesson ({lesson['outcome']}): {deal.get('title')}. "
        f"Channel: {deal.get('source_channel') or 'untracked'}. "
        f"Value: {deal.get('value') or 'n/a'}. Score at close: {deal.get('score')}. "
        f"Stage path: {' | '.join(lesson['stage_path']) or 'direct'}. "
        f"Structured: {json.dumps(lesson)}"
    )
    add_item(org_id, "lesson", content, source_ref=f"deal:{deal['id']}")
    log_activity(org_id, "ai_action", "Deal outcome written to knowledge layer", deal_id=deal["id"])


def record_correction(org_id: str, original: str, correction: str, context: str = "") -> None:
    add_item(
        org_id, "correction",
        f"User correction. Context: {context}. AI said: {original}. Correct version: {correction}",
    )


def search(org_id: str, query: str, limit: int = 8) -> list[dict]:
    """Full-text retrieval over the account's memory."""
    if not query.strip():
        return []
    rows = q(
        """
        select id, kind, content, source_ref, created_at,
               ts_rank(content_tsv, plainto_tsquery('english', %s)) as rank
        from knowledge_items
        where org_id = %s and content_tsv @@ plainto_tsquery('english', %s)
        order by rank desc, created_at desc
        limit %s
        """,
        (query, org_id, query, limit),
    )
    if not rows:
        rows = q(
            "select id, kind, content, source_ref, created_at, 0 as rank from knowledge_items where org_id = %s order by created_at desc limit %s",
            (org_id, limit),
        )
    return rows


def context_block(org_id: str, query: str, limit: int = 6) -> str:
    """A compact context block for the COO's system prompt."""
    items = search(org_id, query, limit)
    if not items:
        return "No knowledge items yet."
    lines = []
    for item in items:
        content = item["content"][:600]
        lines.append(f"[{item['kind']}] {content}")
    return "\n".join(lines)
