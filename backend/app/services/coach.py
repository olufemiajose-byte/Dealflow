"""The Coach: conversational support trained on per-identity SOPs.

Different job from the COO. The COO manages this business from its live
data; the Coach teaches the craft: best practices, standards, and playbooks
for the caller's identity, blended with the org's own uploaded SOPs so
advice bends toward how this operation actually runs.

Without an API key the Coach still works: keyword retrieval over the
playbook returns the relevant SOP sections verbatim.
"""
import re
from typing import Any

from ..db import q1
from ..playbooks import playbook_for
from .anthropic_client import complete, ai_available
from .coo import normalize_messages
from .knowledge import search as knowledge_search


def _retrieve(role_key: str, query: str, limit: int = 2) -> list[dict]:
    """Rank playbook sections by keyword overlap with the question."""
    words = set(re.findall(r"[a-z]{3,}", query.lower()))
    scored = []
    for section in playbook_for(role_key):
        text = (section["title"] + " " + section["topic"] + " " + section["content"]).lower()
        score = sum(text.count(w) for w in words)
        scored.append((score, section))
    scored.sort(key=lambda x: -x[0])
    top = [s for score, s in scored[:limit] if score > 0]
    return top or [scored[0][1]] if scored else []


def coach_chat(org_id: str, user_id: str, messages: list[dict]) -> dict[str, Any]:
    profile = q1("select role_key from profiles where org_id = %s and user_id = %s", (org_id, user_id)) or {}
    role_key = profile.get("role_key") or "established_operator"
    last_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")

    sections = _retrieve(role_key, str(last_user))
    org_sops = [
        k for k in knowledge_search(org_id, str(last_user)[:300], 3)
        if k["kind"] in ("sop", "criteria", "lesson")
    ]

    if not ai_available():
        parts = []
        for s in sections:
            parts.append(f"{s['title']}. {s['content']}")
        if org_sops:
            parts.append("From your own playbook: " + org_sops[0]["content"][:400])
        return {
            "message": "\n\n".join(parts),
            "sources": [s["title"] for s in sections],
        }

    playbook_text = "\n\n".join(f"[{s['title']}]\n{s['content']}" for s in playbook_for(role_key))
    org_text = "\n".join(f"[org {k['kind']}] {k['content'][:500]}" for k in org_sops) or "None uploaded yet."
    normalized = normalize_messages(messages, limit=16)
    if not normalized:
        return {
            "message": "Ask a specific operating question and I will pull the relevant playbook section.",
            "sources": [s["title"] for s in sections],
        }
    result = complete(
        org_id, user_id,
        system=(
            "You are the Coach inside DealFlow, the operating system for real estate businesses. "
            "You teach best practices for the user's identity from the playbook below. You are support "
            "and training, not the COO: you do not read their pipeline or propose data writes, you "
            "answer how-to and standards questions with specific, actionable practice. When the org's "
            "own SOPs conflict with the general playbook, their SOPs win; say so. If a question is "
            "outside real estate operations, redirect briefly. Calm operator register, no hype, "
            "periods and commas only, never em dashes or en dashes. Under 200 words unless asked to go deep.\n\n"
            f"IDENTITY PLAYBOOK ({role_key}):\n{playbook_text}\n\n"
            f"THIS ORG'S OWN SOPS AND LESSONS:\n{org_text}"
        ),
        messages=normalized,
        tier="drafting",
        max_tokens=800,
    )
    return {
        "message": result["text"] or "The Coach needs a moment. Ask that again.",
        "sources": [s["title"] for s in sections],
    }
