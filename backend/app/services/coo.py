"""The AI COO chat. Always available, answers from live data, proposes writes.

Every write is a proposal the UI confirms before services/actions.py commits
it. Context on every turn: the user's profile, the onboarding transcript
retrieval, the live pipeline, and the knowledge layer. Prompt caching keeps
the standing context cheap.
"""
from typing import Any
from uuid import UUID

from ..db import q, q1
from ..role_config import get_role
from .anthropic_client import complete, ai_available
from .knowledge import context_block
from .deal_review import ReviewTarget, review_reply

COO_TOOLS = [
    {
        "name": "review_deal",
        "description": (
            "Review one identified deal's notes and record, draft a decision brief, and offer to save it. "
            "Use this for deal review requests. Ask which deal if the target is unclear."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "deal_id": {"type": "string"},
                "criteria": {
                    "type": "string",
                    "maxLength": 4000,
                    "description": "Criteria the user supplied for this review.",
                },
            },
            "required": ["deal_id"],
        },
    },
    {
        "name": "create_task",
        "description": "Create a task, optionally attached to a deal.",
        "input_schema": {"type": "object", "properties": {
            "title": {"type": "string"}, "deal_id": {"type": "string"},
            "due_in_days": {"type": "integer"}}, "required": ["title"]},
    },
    {
        "name": "set_next_action",
        "description": "Set or update a deal's next action and due date. Keeps the heartbeat honest.",
        "input_schema": {"type": "object", "properties": {
            "deal_id": {"type": "string"}, "next_action": {"type": "string"},
            "due_in_days": {"type": "integer"}}, "required": ["deal_id", "next_action"]},
    },
    {
        "name": "move_stage",
        "description": "Move a deal to another pipeline stage.",
        "input_schema": {"type": "object", "properties": {
            "deal_id": {"type": "string"}, "stage": {"type": "string"}},
            "required": ["deal_id", "stage"]},
    },
    {
        "name": "save_draft",
        "description": "Save a drafted email, SMS, or letter to a deal for the user to copy out and send.",
        "input_schema": {"type": "object", "properties": {
            "deal_id": {"type": "string"}, "title": {"type": "string"},
            "doc_type": {"type": "string"}, "body": {"type": "string"}},
            "required": ["title", "body"]},
    },
    {
        "name": "generate_document",
        "description": "Generate a contract or document from a role template for a deal.",
        "input_schema": {"type": "object", "properties": {
            "deal_id": {"type": "string"}, "template_key": {"type": "string"}},
            "required": ["deal_id", "template_key"]},
    },
]

TOOL_TO_ACTION = {
    "create_task": "create_task",
    "set_next_action": "set_next_action",
    "move_stage": "move_stage",
    "save_draft": "save_draft",
    "generate_document": "generate_document",
}


def _pipeline_context(org_id: str) -> str:
    deals = q(
        """
        select d.id, d.title, d.stage, d.score, d.probability, d.value, d.next_action,
               d.next_action_due, u.full_name as owner
        from deals d left join users u on u.id = d.owner_user_id
        where d.org_id = %s and d.status = 'active'
        order by d.updated_at desc limit 40
        """,
        (org_id,),
    )
    if not deals:
        return "Pipeline is empty."
    lines = [
        f"- [{d['id']}] {d['title']} | stage {d['stage']} | score {d['score']} | p {d['probability']} | "
        f"value {d['value'] or 'n/a'} | next: {d['next_action'] or 'MISSING'} due {d['next_action_due'] or 'MISSING'} | owner {d['owner']}"
        for d in deals
    ]
    return "\n".join(lines)


def chat(
    org_id: str, user_id: str, messages: list[dict], *, review_target: ReviewTarget | None = None,
) -> dict[str, Any]:
    profile = q1("select * from profiles where org_id = %s and user_id = %s", (org_id, user_id)) or {}
    role = get_role(profile.get("role_key") or "land_investor")
    last_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
    if not ai_available():
        return _mock_chat(org_id, last_user)

    knowledge = context_block(org_id, str(last_user)[:300], 6)
    system = (
        "You are the AI COO inside DealFlow, the operating system this user runs their real estate "
        "business on. You are their operating partner, not support. You answer from the live data below, "
        "you propose concrete writes through tools, and you never invent records or numbers.\n\n"
        "For a request to review a deal or assess whether it is ready to advance, use review_deal with "
        "the matching pipeline ID. Ask the user if there is no clear match.\n"
        "Register: calm, direct, operator. No hype. Periods and commas only, never em dashes or en dashes.\n"
        "When the user asks you to do something that changes data, call the matching tool. The UI asks the "
        "user to confirm before anything commits, so propose decisively.\n"
        "The heartbeat rule: every deal must carry a score, an owner, a probability, and a next action with "
        "a due date. If you see a violation, say so and propose the fix.\n\n"
        f"USER PROFILE: role {profile.get('role_key')}, goals {profile.get('goals')}, "
        f"bottleneck {profile.get('bottleneck')}, markets {profile.get('markets')}, "
        f"buy box {profile.get('buy_box')}.\n"
        f"ROLE LANGUAGE: stages are labeled {role.get('stage_labels')}.\n\n"
        f"LIVE PIPELINE:\n{_pipeline_context(org_id)}\n\n"
        f"ACCOUNT KNOWLEDGE:\n{knowledge}"
    )
    if review_target:
        system += (
            f"\n\nThe current request matched deal ID {review_target.deal_id}. Call review_deal with this ID "
            "and use the conversation to identify any deal-specific criteria the user provided."
        )
    result = complete(
        org_id, user_id,
        system=system,
        messages=messages[-24:],
        tier="reasoning",
        max_tokens=1500,
        tools=COO_TOOLS,
    )
    proposed = []
    review = None
    for call in result["tool_calls"]:
        if call["name"] == "review_deal" and review is None:
            params = call["input"]
            try:
                deal_id = review_target.deal_id if review_target else str(UUID(str(params.get("deal_id", ""))))
            except ValueError:
                return {"message": "Which deal should I review? Send me its title from Pipeline.", "proposed_actions": []}
            criteria = params.get("criteria")
            if isinstance(criteria, str) and len(criteria) > 4000:
                return {"message": "Please shorten the deal-specific criteria to 4,000 characters.", "proposed_actions": []}
            review = review_reply(org_id, user_id, deal_id, criteria if isinstance(criteria, str) else "")
        action_type = TOOL_TO_ACTION.get(call["name"])
        if action_type:
            proposed.append({
                "type": action_type,
                "label": _action_label(call["name"], call["input"]),
                "payload": call["input"],
            })
    if review is not None:
        if review["proposed_actions"]:
            review["proposed_actions"].extend(proposed)
        return review
    if review_target:
        reply = review_reply(org_id, user_id, review_target.deal_id)
        reply["message"] += (
            "\n\nEarlier chat criteria could not be applied. To include them, send \"Criteria:\" followed by "
            "your criteria, then repeat the review."
        )
        return reply
    text = result["text"]
    if not text and proposed:
        text = "Here is what I propose. Confirm and I will write it."
    if not text:
        return _mock_chat(org_id, last_user)
    return {"message": text, "proposed_actions": proposed}


def _action_label(tool: str, inp: dict) -> str:
    if tool == "create_task":
        return f"Create task: {inp.get('title', '')[:50]}"
    if tool == "set_next_action":
        return f"Set next action: {inp.get('next_action', '')[:50]}"
    if tool == "move_stage":
        return f"Move deal to {inp.get('stage', '')}"
    if tool == "save_draft":
        return f"Save draft: {inp.get('title', '')[:50]}"
    if tool == "generate_document":
        return f"Generate document: {inp.get('template_key', '')}"
    return tool


def _mock_chat(org_id: str, last_user: str) -> dict[str, Any]:
    counts = q(
        "select stage, count(*) as n from deals where org_id = %s and status = 'active' group by stage order by n desc",
        (org_id,),
    )
    defects = q1(
        """
        select count(*) as n from deals where org_id = %s and status = 'active'
          and stage not in ('closed_won','closed_lost','filtered_out')
          and (next_action is null or next_action = '' or next_action_due is null or next_action_due < current_date)
        """,
        (org_id,),
    )
    due = q1(
        "select count(*) as n from tasks where org_id = %s and not done and due_date <= current_date",
        (org_id,),
    )
    summary = ", ".join(f"{c['n']} in {c['stage']}" for c in counts[:5]) or "an empty pipeline"
    return {
        "message": (
            "The full COO comes online when an Anthropic API key is configured. From live data right now: "
            f"you have {summary}. Deals missing a current next action: {defects['n']}. Tasks due: {due['n']}. "
            "The pipeline view and briefing carry the one-click fixes."
        ),
        "proposed_actions": [],
    }
