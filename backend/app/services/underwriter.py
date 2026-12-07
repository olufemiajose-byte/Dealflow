"""The underwriter subagent. Deterministic calculators per role, with an AI
analysis layer on top when a key is configured.

The math is code, not model output. The AI narrates and pressure-tests; it
never invents the numbers. Land methodology: buildability and highest and
best use drive value, underwrite to spread and exit liquidity, never a hero
price, and never an exit that depends on appreciation.
"""
from statistics import median
from typing import Any

from ..db import q1
from .anthropic_client import complete, ai_available
from .datatree import DataTreeConnector


def land_offer(prop: dict, comps: list[dict], buy_box: dict) -> dict[str, Any]:
    acreage = float(prop.get("acreage") or 0) or 1.0
    sold = [c for c in comps if c.get("status") == "sold" and c.get("price_per_acre")]
    live = [c for c in comps if c.get("status") == "for_sale" and c.get("price_per_acre")]
    sold_ppa = median([c["price_per_acre"] for c in sold]) if sold else None
    live_ppa = median([c["price_per_acre"] for c in live]) if live else None
    basis_ppa = sold_ppa or live_ppa or (float(prop.get("assessed_value") or 0) / acreage if prop.get("assessed_value") else 4000)
    market_value = round(basis_ppa * acreage)
    target_pct = float(buy_box.get("target_offer_pct", 0.45))
    max_offer_cap = buy_box.get("max_offer")
    offer = round(market_value * target_pct)
    if max_offer_cap:
        offer = min(offer, int(max_offer_cap))
    doms = [c["days_on_market"] for c in comps if c.get("days_on_market")]
    median_dom = int(median(doms)) if doms else None
    max_dom = int(buy_box.get("max_days_on_market", 180))
    flags = []
    if median_dom and median_dom > max_dom:
        flags.append(f"Market velocity flag: median days on market is {median_dom}, above your {max_dom} day criterion. Reject slow markets or price for the wait.")
    if prop.get("flood_zone") in ("A", "AE", "VE"):
        flags.append(f"Flood zone {prop['flood_zone']}. Buildability is the value driver in land; price the constraint.")
    if prop.get("wetlands"):
        flags.append("Wetlands overlay indicated. Confirm with NWI and county Environmental Health.")
    if prop.get("slope_flag") == "steep":
        flags.append("Steep slope flag. Build cost or unbuildable risk; verify before offer.")
    spread = market_value - offer
    return {
        "calculator": "land_offer",
        "acreage": acreage,
        "sold_comp_ppa": sold_ppa,
        "for_sale_comp_ppa": live_ppa,
        "market_value_estimate": market_value,
        "target_offer_pct": target_pct,
        "recommended_offer": offer,
        "projected_spread": spread,
        "median_days_on_market": median_dom,
        "flags": flags,
        "rule": "Offer math holds to strict buying criteria. No exit that depends on appreciation.",
    }


def quick_comp(inputs: dict) -> dict[str, Any]:
    arv = float(inputs.get("arv", 0))
    repairs = float(inputs.get("repairs", 0))
    fee = float(inputs.get("assignment_fee", 10000))
    mao = arv * 0.7 - repairs - fee
    return {
        "calculator": "quick_comp",
        "arv": arv, "repairs": repairs, "assignment_fee": fee,
        "max_allowable_offer": round(mao),
        "rule": "MAO = 70 percent of ARV minus repairs minus your fee.",
    }


def multifamily(inputs: dict) -> dict[str, Any]:
    gsi = float(inputs.get("gross_income", 0))
    vacancy = float(inputs.get("vacancy_pct", 0.05))
    expenses = float(inputs.get("operating_expenses", 0))
    price = float(inputs.get("price", 0))
    down = float(inputs.get("down_payment", price * 0.25 if price else 0))
    rate = float(inputs.get("interest_rate", 0.065))
    amort_years = int(inputs.get("amortization_years", 30))
    egi = gsi * (1 - vacancy)
    noi = egi - expenses
    cap = (noi / price) if price else None
    loan = price - down
    monthly_rate = rate / 12
    n = amort_years * 12
    debt_service = (loan * monthly_rate / (1 - (1 + monthly_rate) ** -n)) * 12 if loan > 0 and monthly_rate > 0 else 0
    cash_flow = noi - debt_service
    return {
        "calculator": "multifamily",
        "effective_gross_income": round(egi),
        "noi": round(noi),
        "expense_ratio": round(expenses / egi, 3) if egi else None,
        "cap_rate": round(cap, 4) if cap else None,
        "annual_debt_service": round(debt_service),
        "dscr": round(noi / debt_service, 2) if debt_service else None,
        "cash_flow": round(cash_flow),
        "cash_on_cash": round(cash_flow / down, 4) if down else None,
    }


def commission(inputs: dict) -> dict[str, Any]:
    price = float(inputs.get("price", 0))
    rate = float(inputs.get("commission_pct", 0.03))
    split = float(inputs.get("split_pct", 0.8))
    gross = price * rate
    return {
        "calculator": "commission",
        "gross_commission": round(gross),
        "your_side": round(gross * split),
        "brokerage_side": round(gross * (1 - split)),
    }


def flip(inputs: dict) -> dict[str, Any]:
    arv = float(inputs.get("arv", 0))
    repairs = float(inputs.get("repairs", 0))
    mao = arv * 0.7 - repairs
    return {"calculator": "flip", "arv": arv, "repairs": repairs, "max_allowable_offer": round(mao), "projected_profit": round(arv * 0.3 - repairs * 0)}


def rental(inputs: dict) -> dict[str, Any]:
    rent = float(inputs.get("monthly_rent", 0))
    expenses = float(inputs.get("monthly_expenses", 0))
    price = float(inputs.get("price", 0))
    annual = (rent - expenses) * 12
    return {
        "calculator": "rental",
        "annual_cash_flow": round(annual),
        "cap_rate": round(annual / price, 4) if price else None,
        "one_percent_rule": round(rent / price, 4) if price else None,
    }


def str_calc(inputs: dict) -> dict[str, Any]:
    adr = float(inputs.get("adr", 0))
    occupancy = float(inputs.get("occupancy_pct", 0.6))
    monthly_costs = float(inputs.get("monthly_costs", 0))
    monthly_rev = adr * 30.4 * occupancy
    return {
        "calculator": "str",
        "projected_monthly_revenue": round(monthly_rev),
        "projected_monthly_profit": round(monthly_rev - monthly_costs),
        "revpar": round(adr * occupancy, 2),
    }


def lender(inputs: dict) -> dict[str, Any]:
    loan = float(inputs.get("loan_amount", 0))
    value = float(inputs.get("property_value", 0))
    rate = float(inputs.get("interest_rate", 0.12))
    points = float(inputs.get("points", 2))
    months = int(inputs.get("term_months", 12))
    interest = loan * rate * months / 12
    fees = loan * points / 100
    return {
        "calculator": "lender",
        "ltv": round(loan / value, 3) if value else None,
        "total_interest": round(interest),
        "points_income": round(fees),
        "annualized_yield": round((interest + fees) / loan / (months / 12), 4) if loan and months else None,
    }


CALCULATORS = {
    "land_offer": None,  # handled specially, needs comps
    "quick_comp": quick_comp,
    "multifamily": multifamily,
    "commission": commission,
    "flip": flip,
    "rental": rental,
    "str": str_calc,
    "lender": lender,
}


def underwrite_deal(org_id: str, user_id: str, deal_id: str, calculator: str | None, inputs: dict) -> dict[str, Any]:
    deal = q1("select * from deals where id = %s and org_id = %s", (deal_id, org_id))
    if not deal:
        return {"error": "Deal not found"}
    profile = q1("select buy_box, exit_strategy, role_key from profiles where org_id = %s limit 1", (org_id,)) or {}
    role_key = deal.get("role_context") or profile.get("role_key") or "land_investor"
    calc_key = calculator or {"land_investor": "land_offer", "wholesaler": "quick_comp",
                              "multifamily_investor": "multifamily", "broker_agent": "commission",
                              "residential_flipper": "flip", "section8_rental": "rental",
                              "str_operator": "str", "private_lender": "lender"}.get(role_key, "quick_comp")

    prop = None
    comps: list[dict] = []
    if deal.get("property_id"):
        prop = q1("select * from properties where id = %s and org_id = %s", (deal["property_id"], org_id))
    if calc_key == "land_offer":
        if not prop:
            return {"error": "Attach a property to this deal to underwrite land."}
        connector = DataTreeConnector()
        comps = connector.comps(prop)
        if not comps:
            return {"error": "Live comparable sales are unavailable. DealFlow can't calculate a land offer without them."}
        result = land_offer(prop, comps, (profile.get("buy_box") or {}))
        result["comps_source"] = "demo"
    else:
        fn = CALCULATORS.get(calc_key)
        if not fn:
            return {"error": f"Unknown calculator {calc_key}"}
        result = fn(inputs)

    exit_strategy = (profile.get("exit_strategy") or "").lower()
    if "appreciation" in exit_strategy:
        result.setdefault("flags", []).append(
            "Your stated exit strategy leans on appreciation. The system does not underwrite speculation; the exit must work at today's prices."
        )

    if ai_available():
        analysis = complete(
            org_id, user_id,
            system=(
                "You are the underwriting analyst inside DealFlow, a real estate operating system. "
                "You receive deterministic calculator output. Pressure-test it as an operator: name the "
                "binding constraint, the realistic exit, and the walk-away condition. Never soften a flag. "
                "Never rely on appreciation. Calm operator register, no hype, periods and commas only, "
                "never em dashes. 150 words maximum."
            ),
            messages=[{"role": "user", "content": f"Deal: {deal['title']}. Calculator output: {result}. Comps: {comps[:6] if comps else 'none'}."}],
            tier="reasoning",
            max_tokens=600,
        )
        if analysis["text"]:
            result["ai_analysis"] = analysis["text"]
    if "ai_analysis" not in result:
        flags = result.get("flags", [])
        result["ai_analysis"] = (
            "Numbers computed from comps and your criteria. "
            + (f"Watch items: {' '.join(flags)} " if flags else "No structural flags on this one. ")
            + "Confirm access, title, and the exit buyer before money moves."
        )
    result["comps"] = comps
    return result
