"""The Land module brain. The land-deal-engine methodology as a subagent.

County research produces the County Land Audit: underwriting from sold and
for-sale comps segmented by size, the highest and best use of the typical
parcel, the dominant buildability constraint, the title, closing, zoning,
environmental, and seasonal realities, the deploy / pass / conditional read,
and the defensible acquisition target. The same seller archetypes that drive
the analysis drive the outreach copy in services/outreach.py, so there is no
translation step and no drift.

Standard: precision over volume, defensible over impressive. Buildability and
highest and best use drive value in land, not acreage. Underwrite to spread
and exit liquidity, never a hero price. Reject slow markets. No exit that
depends on appreciation.
"""
import hashlib
import random
from typing import Any

from .anthropic_client import complete, ai_available
from .knowledge import add_item
from .outreach import ARCHETYPES

AUDIT_SYSTEM = """You are the county land analyst inside DealFlow, running the Go Land methodology.

Produce a County Land Audit for the county given. Structure, exactly these sections:
1. Market read: sold vs for-sale supply by size band, median price per acre by band, days on market, exit liquidity read.
2. Highest and best use of the typical parcel, from the built environment and zoning reality.
3. The one dominant buildability constraint (septic, slope, flood, access, or utilities) and how it prices in.
4. Title, closing, zoning, environmental, and seasonal realities.
5. Seller pain points: which archetypes are live here (absentee, heirs, tax-delinquent, failed-buildability, distressed, legacy-large-tract), ranked, and the single dominant one.
6. The verdict: deploy, conditional, or pass, with the defensible acquisition target as a percent of market.

Rules: every number you are not certain of gets flagged as an assumption. Precision over volume, defensible over impressive. Never underwrite to appreciation. Calm operator register, no hype, periods and commas only, never em dashes or en dashes. 450 words maximum."""


def _seed(*parts: str) -> random.Random:
    return random.Random(int(hashlib.sha256("|".join(parts).encode()).hexdigest()[:12], 16))


def _mock_audit(county: str, state: str) -> dict[str, Any]:
    rng = _seed(county.lower(), state.lower())
    dom = rng.randint(60, 240)
    ppa_small = rng.randint(8000, 35000)
    ppa_mid = int(ppa_small * rng.uniform(0.45, 0.7))
    ppa_large = int(ppa_mid * rng.uniform(0.5, 0.75))
    constraint = rng.choice(["septic feasibility", "slope", "floodplain", "legal access", "utility distance"])
    archetype = rng.choice(["absentee", "heirs", "tax-delinquent", "legacy-large-tract"])
    sold_ratio = round(rng.uniform(0.6, 1.8), 2)
    verdict = "deploy" if (dom < 150 and sold_ratio > 0.9) else ("conditional" if dom < 200 else "pass")
    target_pct = 45 if verdict == "deploy" else (40 if verdict == "conditional" else 35)
    hbu = rng.choice([
        "single family homesite for owner-builders",
        "recreational hold with cabin potential",
        "minor subdivision into 2 to 4 homesites",
        "manufactured home placement",
    ])
    return {
        "county": county, "state": state, "verdict": verdict,
        "market": {
            "median_ppa_under_5ac": ppa_small,
            "median_ppa_5_to_20ac": ppa_mid,
            "median_ppa_over_20ac": ppa_large,
            "median_days_on_market": dom,
            "sold_to_listed_ratio": sold_ratio,
        },
        "highest_and_best_use": hbu,
        "dominant_constraint": constraint,
        "dominant_archetype": archetype,
        "archetype_label": ARCHETYPES[archetype]["label"],
        "acquisition_target_pct": target_pct,
        "narrative": (
            f"{county} County, {state}. Median days on market runs {dom}, sold to listed ratio {sold_ratio}. "
            f"Small parcels clear near ${ppa_small:,} per acre, mid tracts near ${ppa_mid:,}, large tracts near ${ppa_large:,}. "
            f"Highest and best use of the typical parcel is {hbu}. The dominant buildability constraint is {constraint}; "
            f"price it into every offer. The live seller pain point is the {ARCHETYPES[archetype]['label'].lower()}. "
            f"Verdict: {verdict}, acquiring at {target_pct} percent of defensible market value. "
            "Figures are fixture data. Wire DataTree and the AI for live numbers. Every exit is priced at today's market; appreciation is not underwriting."
        ),
        "mock": True,
    }


def county_research(org_id: str, user_id: str, county: str, state: str, buy_box: dict | None = None) -> dict[str, Any]:
    if not ai_available():
        result = _mock_audit(county, state)
    else:
        response = complete(
            org_id, user_id,
            system=AUDIT_SYSTEM,
            messages=[{"role": "user", "content": (
                f"Go Land {county} County, {state}. "
                f"Buyer's criteria: {buy_box or 'not set, use defaults: 45 percent of market, max 180 days on market'}."
            )}],
            tier="reasoning",
            max_tokens=1600,
        )
        mock = _mock_audit(county, state)
        result = {
            "county": county, "state": state,
            "narrative": response["text"] or mock["narrative"],
            "market": mock["market"],
            "dominant_archetype": mock["dominant_archetype"],
            "archetype_label": mock["archetype_label"],
            "verdict": mock["verdict"],
            "acquisition_target_pct": mock["acquisition_target_pct"],
            "mock": not bool(response["text"]),
        }
    # The audit becomes account memory: the next campaign in this market
    # starts from intelligence, not zero.
    add_item(
        org_id, "criteria",
        f"County audit: {county} County, {state}. Verdict {result['verdict']}. "
        f"Dominant archetype: {result.get('archetype_label')}. {result['narrative'][:1500]}",
        source_ref=f"county:{county},{state}",
    )
    return result
