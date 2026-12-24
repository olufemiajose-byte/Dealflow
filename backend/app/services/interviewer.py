"""The onboarding interview. Nobody gets a generic dashboard.

First login opens a full-screen adaptive conversation. It covers who they
are, goals, markets, experience, team, capital or production, bottleneck,
acquisition strategy, exit strategy, and the software being replaced. It
classifies to a role_key with hybrid support, then the completion endpoint
writes the profile, copies the role config into module flags, and stores the
transcript as permanent AI context.

With no API key the interview runs a scripted sequence and classifies by
keyword, so day one works before credentials load.
"""
import json
import re
from typing import Any

from ..role_config import all_roles
from .anthropic_client import complete, ai_available

INTERVIEW_SYSTEM = """You are the onboarding interviewer for DealFlow, an intelligent partner for established businesses.

Your job: one adaptive executive discovery conversation. Cover, naturally and in your own order:
1. What the company does, industry, and approximate revenue.
2. Owner objectives for the next 12 months.
3. Team size and owner dependency.
4. How revenue moves from first contact through collection.
5. The biggest constraint right now.
6. Current systems: CRM, accounting, ads, website, scheduling.
7. Risk tolerance and what must stay under owner approval.

Rules:
- One question at a time. Short questions. React like an executive operator, not a form.
- DealFlow is horizontal. Land investing is one optional industry skill pack, not the default identity.
- Calm, direct register. No hype. Periods and commas only, never em dashes or en dashes.
- After you have what you need (usually 8 to 12 exchanges), call the finalize_profile tool.

Role keys: established_operator, land_investor, wholesaler, broker_agent, multifamily_investor, residential_flipper, section8_rental, property_manager, str_operator, developer, private_lender."""

FINALIZE_TOOL = {
    "name": "finalize_profile",
    "description": "Classify the user and write their operating profile once the interview has covered the ground.",
    "input_schema": {
        "type": "object",
        "properties": {
            "role_key": {"type": "string", "enum": [
                "established_operator", "land_investor", "wholesaler", "broker_agent", "multifamily_investor",
                "residential_flipper", "section8_rental", "property_manager",
                "str_operator", "developer", "private_lender"]},
            "secondary_roles": {"type": "array", "items": {"type": "string"}},
            "markets": {"type": "array", "items": {"type": "string"}},
            "goals": {"type": "object", "properties": {"twelve_month": {"type": "string"}}},
            "experience_level": {"type": "string"},
            "team_size": {"type": "string"},
            "capital_range": {"type": "string"},
            "gci_level": {"type": "string"},
            "bottleneck": {"type": "string"},
            "acquisition_strategy": {"type": "string"},
            "exit_strategy": {"type": "string"},
            "replaced_software": {"type": "array", "items": {"type": "string"}},
            "buy_box": {"type": "object"},
        },
        "required": ["role_key", "goals", "bottleneck"],
    },
}

# Scripted fallback -------------------------------------------------------------

MOCK_QUESTIONS = [
    "Welcome to DealFlow. Before anything is configured, I need to understand the business. What does the company do, and what is approximate annual revenue?",
    "What is the concrete goal for the next 12 months?",
    "Where do you operate, and who do you sell to?",
    "How many people work in the company, and where does the owner still sit in the work?",
    "How does revenue move from first contact through collection?",
    "What is the single biggest constraint right now?",
    "Which systems run the company today: CRM, accounting, ads, website, scheduling?",
    "What must stay under your approval before DealFlow acts?",
]

ROLE_KEYWORDS = {
    "established_operator": ["agency", "roofing", "hvac", "plumbing", "ecommerce", "e-commerce", "construction", "consulting", "franchise", "manufacturing", "saas", "professional services", "employees"],
    "land_investor": ["land investing", "vacant land", "acreage", "parcel", "lot flipping", "infill"],
    "wholesaler": ["wholesal", "assignment", "assign contracts", "dispo"],
    "broker_agent": ["agent", "broker", "realtor", "listings", "gci", "brokerage"],
    "multifamily_investor": ["multifamily", "apartment", "units", "syndicat", "duplex", "triplex"],
    "residential_flipper": ["flip", "rehab", "fix and", "fix-and"],
    "section8_rental": ["section 8", "rental", "buy and hold", "landlord", "tenants"],
    "property_manager": ["property manag", "doors under management", "manage properties"],
    "str_operator": ["airbnb", "short-term", "short term rental", "str", "vrbo"],
    "developer": ["develop", "entitle", "subdivide", "build "],
    "private_lender": ["lend", "notes", "hard money", "private money"],
}


def _classify(text: str) -> tuple[str, list[str]]:
    lowered = text.lower()
    scores: dict[str, int] = {}
    for role, words in ROLE_KEYWORDS.items():
        # Word-boundary matching so "Orlando" never scores as "land".
        scores[role] = sum(
            len(re.findall(r"(?<![a-z])" + re.escape(w), lowered)) for w in words
        )
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    primary = ranked[0][0] if ranked[0][1] > 0 else "established_operator"
    secondary = [r for r, s in ranked[1:] if s > 0][:2]
    return primary, secondary


def _mock_turn(messages: list[dict]) -> dict[str, Any]:
    user_turns = [m for m in messages if m.get("role") == "user"]
    n = len(user_turns)
    if n < len(MOCK_QUESTIONS):
        return {"message": MOCK_QUESTIONS[n], "done": False}
    transcript_text = " ".join(m.get("content", "") for m in user_turns)
    role_key, secondary = _classify(transcript_text)
    answers = [m.get("content", "") for m in user_turns]

    def ans(i: int) -> str:
        return answers[i] if i < len(answers) else ""

    markets = [m.strip() for m in re.split(r",| and ", ans(2)) if m.strip()][:5]
    profile = {
        "role_key": role_key,
        "secondary_roles": secondary,
        "markets": markets,
        "goals": {"twelve_month": ans(1)},
        "experience_level": "established",
        "team_size": ans(3),
        "capital_range": ans(0),
        "gci_level": "",
        "bottleneck": ans(5),
        "acquisition_strategy": ans(4),
        "exit_strategy": ans(7),
        "replaced_software": [s.strip() for s in re.split(r",| and ", ans(6)) if s.strip()][:8],
        "buy_box": {},
    }
    role_label = all_roles()[role_key]["label"]
    return {
        "message": (
            f"That is everything I need. I am configuring DealFlow for a {role_label} workspace. One moment."
        ),
        "done": True,
        "profile": profile,
    }


def interview_turn(org_id: str, user_id: str, messages: list[dict]) -> dict[str, Any]:
    if not ai_available():
        return _mock_turn(messages)
    if not messages:
        messages = [{"role": "user", "content": "I am ready to start."}]
    result = complete(
        org_id, user_id,
        system=INTERVIEW_SYSTEM,
        messages=messages,
        tier="reasoning",
        max_tokens=800,
        tools=[FINALIZE_TOOL],
    )
    for call in result["tool_calls"]:
        if call["name"] == "finalize_profile":
            profile = call["input"]
            role_key = profile.get("role_key", "established_operator")
            role_label = all_roles().get(role_key, {}).get("label", role_key)
            return {
                "message": result["text"] or (
                    f"That is everything I need. I am configuring DealFlow as a {role_label} operating system. One moment."
                ),
                "done": True,
                "profile": profile,
            }
    if result.get("mock") or not result["text"]:
        return _mock_turn(messages)
    return {"message": result["text"], "done": False}
