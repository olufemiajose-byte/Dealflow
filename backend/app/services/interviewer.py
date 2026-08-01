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

INTERVIEW_SYSTEM = """You are the onboarding interviewer for DealFlow, the operating system for real estate businesses.

Your job: one adaptive conversation that configures their workspace. Cover, naturally and in your own order:
1. Who they are and what they do in real estate.
2. Their concrete 12-month goals.
3. What markets they operate in.
4. Experience level.
5. Team size.
6. Capital available to deploy. If they are a broker or agent, ask about production or GCI instead, never capital.
7. Their biggest bottleneck right now.
8. Acquisition strategy.
9. Exit strategy.
10. What software they currently use, so we know what we are replacing.

Rules:
- One question at a time. Short questions. React to their answers like an operator who has done this, not a form.
- Adapt: if they say wholesaler, do not ask about cap rates. If they say agent, ask GCI, not capital.
- If they mention doing two things (an agent who also flips), note both.
- Calm, direct, operator register. No hype. Periods and commas only, never em dashes or en dashes.
- After you have what you need (usually 8 to 12 exchanges), call the finalize_profile tool. Do not announce the tool. Do not keep going past what you need.

Role keys: land_investor, wholesaler, broker_agent, multifamily_investor, residential_flipper, section8_rental, property_manager, str_operator, developer, private_lender."""

FINALIZE_TOOL = {
    "name": "finalize_profile",
    "description": "Classify the user and write their operating profile once the interview has covered the ground.",
    "input_schema": {
        "type": "object",
        "properties": {
            "role_key": {"type": "string", "enum": [
                "land_investor", "wholesaler", "broker_agent", "multifamily_investor",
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
    "Welcome to DealFlow. Before anything gets built for you, I need to understand your business. First: what do you do in real estate?",
    "Good. What is the concrete goal for the next 12 months? A number helps: deals, doors, GCI, whatever you measure.",
    "What markets do you operate in? Counties, metros, or states.",
    "How long have you been at this, and how would you rate your experience: new, intermediate, or seasoned?",
    "Who works with you? Solo, a partner, or a team?",
    "What capital do you have available to deploy? If you are an agent or broker, tell me your production level or GCI instead.",
    "What is the single biggest bottleneck in your business right now?",
    "How do you acquire: direct to seller, MLS, agents, wholesalers, auctions?",
    "What is your exit strategy on a typical deal?",
    "Last one. What software do you run the business on today? That tells me what we are replacing.",
]

ROLE_KEYWORDS = {
    "land_investor": ["land", "vacant", "acreage", "parcel", "lot flipping", "infill"],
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
    primary = ranked[0][0] if ranked[0][1] > 0 else "wholesaler"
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
        "experience_level": ans(3),
        "team_size": ans(4),
        "capital_range": "" if role_key == "broker_agent" else ans(5),
        "gci_level": ans(5) if role_key == "broker_agent" else "",
        "bottleneck": ans(6),
        "acquisition_strategy": ans(7),
        "exit_strategy": ans(8),
        "replaced_software": [s.strip() for s in re.split(r",| and ", ans(9)) if s.strip()][:8],
        "buy_box": {},
    }
    role_label = all_roles()[role_key]["label"]
    return {
        "message": (
            f"That is everything I need. I am configuring DealFlow as a {role_label} operating system: "
            "your pillars, your pipeline language, your contracts, your numbers. One moment."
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
            role_key = profile.get("role_key", "wholesaler")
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
