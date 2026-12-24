"""Route a request to the specialized capability that should own it."""
from __future__ import annotations

CAPABILITIES = {
    "strategy": ("goal", "strategy", "constraint", "priority", "annual", "positioning"),
    "finance": ("cash", "margin", "profit", "forecast", "receivable", "payroll", "capital"),
    "sales": ("pipeline", "deal", "follow-up", "follow up", "close", "rep", "proposal", "stalled"),
    "marketing": ("campaign", "ads", "lead", "funnel", "cac", "creative", "website"),
    "operations": ("capacity", "sop", "handoff", "owner dependency", "workflow", "staff"),
    "retention": ("churn", "renewal", "repeat", "retention", "nps"),
    "competition": ("competitor", "competitive", "pricing power", "alternative"),
    "technology": ("integration", "crm", "sync", "tracking", "automation"),
    "accountability": ("commitment", "overdue", "owner", "review date", "did it work"),
}


def route_capability(text: str) -> str:
    hay = (text or "").lower()
    scores = {name: sum(1 for token in tokens if token in hay) for name, tokens in CAPABILITIES.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "strategy"
