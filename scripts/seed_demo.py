#!/usr/bin/env python3
"""Seed a demo organization for each deep role, with a working pipeline.

    python scripts/seed_demo.py

Creates the default Meridian Advisory sample company plus optional industry
skill-pack orgs. Each has a user (password: demo-password-1), contacts, deals,
tasks, activities, campaigns, and a first briefing. Idempotent by email:
existing demo users are skipped.
"""
import os
import sys
import pathlib
import random
from datetime import date, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from scripts_env import load_env  # noqa: E402

load_env()

from app.auth import hash_password  # noqa: E402
from app.db import q1, execute, jsonb  # noqa: E402
from app.role_config import resolve_module_flags  # noqa: E402
from app.services.briefing import build_briefing  # noqa: E402
from app.services.datatree import fetch_and_store  # noqa: E402
from app.services.kpi import snapshot_org  # noqa: E402
from app.services.watch_rules import evaluate_org  # noqa: E402

PASSWORD = "demo-password-1"

DEMOS = [
    {
        "email": "demo@dealflow.app", "name": "Maya Chen", "org": "Meridian Advisory",
        "role": "established_operator",
        "profile": {
            "markets": ["United States"],
            "goals": {"twelve_month": "Grow collected revenue from 12.4M to 16M without adding owner hours"},
            "experience_level": "established", "team_size": "48 employees",
            "capital_range": "12.4M revenue", "bottleneck": "collections fell while ad spend stayed stable",
            "acquisition_strategy": "paid search, referrals, and a mobile application funnel",
            "exit_strategy": "owner approval required for live website, spend, and outbound changes",
            "buy_box": {},
        },
        "contacts": [
            ("Priya", "Shah", "client"), ("Owen", "Hart", "client"),
            ("Lila", "Nguyen", "client"), ("Marcus", "Cole", "client"),
        ],
        "deals": [
            ("Northwind retainer expansion", "qualification", 180000, 62, "referral"),
            ("Helios implementation", "offer", 240000, 71, "paid_search"),
            ("Aperture annual renewal", "negotiation", 96000, 78, "referral"),
            ("Sable operations engagement", "opportunity", 120000, 55, "paid_search"),
            ("Keel collected engagement", "closed_won", 88000, 90, "referral"),
        ],
        "campaign": ("Q4 demand programs", "email"),
        "sample_finding": True,
    },
    {
        "email": "demo-land@dealflow.app", "name": "Lena Fields", "org": "Fields Land Co",
        "role": "land_investor",
        "profile": {
            "markets": ["Buncombe County NC", "Polk County FL"],
            "goals": {"twelve_month": "Close 30 land deals for 900k net"},
            "experience_level": "seasoned", "team_size": "solo plus one VA",
            "capital_range": "1.2M", "bottleneck": "dispo speed",
            "acquisition_strategy": "direct mail to owners",
            "exit_strategy": "retail flip inside 90 days",
            "buy_box": {"counties": ["Buncombe", "Polk"], "min_acreage": 1, "max_price": 120000, "target_offer_pct": 0.45, "max_days_on_market": 180},
        },
        "contacts": [
            ("Ellen", "Prescott", "seller"), ("Marcus", "Whitfield", "seller"),
            ("Dana", "Okafor", "buyer"), ("Ray", "Lambert", "buyer"),
        ],
        "deals": [
            ("Prescott 12ac Buncombe", "opportunity", 85000, 62, "direct_mail"),
            ("Whitfield 5ac Leicester", "analysis", 42000, 55, "direct_mail"),
            ("Boone estate 24ac", "offer", 130000, 71, "direct_mail"),
            ("Lambert infill lot", "contract", 18500, 80, "sms"),
            ("Osei 3ac Candler", "closed_won", 21000, 90, "direct_mail"),
        ],
        "campaign": ("Buncombe absentee Q3", "mail"),
    },
    {
        "email": "demo-wholesale@dealflow.app", "name": "Casey Rivera", "org": "Rivera Deals",
        "role": "wholesaler",
        "profile": {
            "markets": ["Tampa", "Orlando"],
            "goals": {"twelve_month": "120 assignments, 1.8M in fees"},
            "experience_level": "intermediate", "team_size": "me and a dispo manager",
            "capital_range": "150k", "bottleneck": "buyer list depth",
            "acquisition_strategy": "sms direct to seller",
            "exit_strategy": "assign inside 15 days",
            "buy_box": {"max_price": 250000},
        },
        "contacts": [
            ("Maria", "Santos", "seller"), ("Jim", "Beaufort", "seller"),
            ("Tyler", "Nash", "buyer"), ("Grace", "Okon", "buyer"), ("Vic", "Tran", "buyer"),
        ],
        "deals": [
            ("312 Palmetto Ave", "opportunity", 12000, 50, "sms"),
            ("88 Osprey Ct", "qualification", 15000, 58, "sms"),
            ("1420 Dale Mabry duplex", "contract", 22000, 75, "referral"),
            ("Sanford bungalow", "disposition", 18000, 82, "sms"),
            ("Pine Hills 3/2", "closed_won", 14500, 88, "sms"),
        ],
        "campaign": ("Tampa distressed SMS", "sms"),
    },
    {
        "email": "demo-broker@dealflow.app", "name": "Jordan Ellis", "org": "Ellis Realty Group",
        "role": "broker_agent",
        "profile": {
            "markets": ["Charlotte NC"],
            "goals": {"twelve_month": "48 closings, 720k GCI"},
            "experience_level": "seasoned", "team_size": "team of three",
            "gci_level": "720k target", "bottleneck": "sphere follow-up consistency",
            "acquisition_strategy": "sphere and listings",
            "exit_strategy": "close and nurture for life",
            "buy_box": {},
        },
        "contacts": [
            ("Priya", "Raman", "client"), ("Tom", "Delgado", "client"),
            ("Alicia", "Fontaine", "buyer"), ("Sam", "Whitaker", "seller"),
        ],
        "deals": [
            ("Fontaine buyer search", "qualification", 9000, 55, "referral"),
            ("Whitaker listing 4br", "disposition", 15000, 70, "sphere"),
            ("Raman townhome purchase", "contract", 8200, 85, "referral"),
            ("Delgado condo sale", "closed_won", 11000, 92, "sphere"),
        ],
        "campaign": ("Sphere summer touch", "email"),
    },
    {
        "email": "demo-multifamily@dealflow.app", "name": "Andre Boateng", "org": "Boateng Capital",
        "role": "multifamily_investor",
        "profile": {
            "markets": ["Greenville SC", "Columbia SC"],
            "goals": {"twelve_month": "Acquire 120 units"},
            "experience_level": "seasoned", "team_size": "three partners",
            "capital_range": "4M", "bottleneck": "broker deal flow",
            "acquisition_strategy": "broker relationships and off-market owners",
            "exit_strategy": "hold five years, refi at stabilization",
            "buy_box": {"min_units": 12, "max_price": 6000000},
        },
        "contacts": [
            ("Walt", "Simmons", "broker"), ("Renee", "Castillo", "broker"),
            ("Hal", "Draper", "owner"), ("June", "Park", "lender"),
        ],
        "deals": [
            ("Maple Court 24 units", "analysis", 2100000, 60, "broker"),
            ("Riverside Flats 36 units", "offer", 3400000, 68, "broker"),
            ("Oak Terrace 16 units", "due_diligence", 1500000, 78, "referral"),
            ("Pine Grove 12 units", "closed_won", 1150000, 90, "broker"),
        ],
        "campaign": ("Broker cadence Q3", "email"),
    },
]


def seed_one(demo: dict) -> None:
    if q1("select id from users where email = %s", (demo["email"],)):
        print(f"skip    {demo['email']} (exists)")
        return
    org = q1("insert into organizations (name) values (%s) returning id", (demo["org"],))
    org_id = org["id"]
    user = q1(
        "insert into users (org_id, email, full_name, role_key, password_hash) values (%s, %s, %s, %s, %s) returning id",
        (org_id, demo["email"], demo["name"], demo["role"], hash_password(PASSWORD)),
    )
    user_id = user["id"]
    flags = resolve_module_flags(demo["role"])
    p = demo["profile"]
    execute(
        """
        insert into profiles (org_id, user_id, role_key, markets, goals, experience_level,
          team_size, capital_range, gci_level, bottleneck, acquisition_strategy, exit_strategy,
          buy_box, module_flags, onboarding_transcript, completed_at)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
        """,
        (
            org_id, user_id, demo["role"], jsonb(p.get("markets", [])), jsonb(p.get("goals", {})),
            p.get("experience_level"), p.get("team_size"), p.get("capital_range"), p.get("gci_level"),
            p.get("bottleneck"), p.get("acquisition_strategy"), p.get("exit_strategy"),
            jsonb(p.get("buy_box", {})), jsonb(flags),
            jsonb([{"role": "assistant", "content": "Demo org seeded. The interview was skipped."}]),
        ),
    )
    contact_ids = {}
    for first, last, ctype in demo["contacts"]:
        row = q1(
            "insert into contacts (org_id, first_name, last_name, contact_type, phone, email, last_contacted_at) values (%s, %s, %s, %s, %s, %s, now() - interval '40 days') returning id",
            (org_id, first, last, ctype, "555-0100", f"{first.lower()}.{last.lower()}@example.com"),
        )
        contact_ids[f"{first} {last}"] = row["id"]

    rng = random.Random(demo["email"])
    for i, (title, stage, value, score, channel) in enumerate(demo["deals"]):
        prop_id = None
        if demo["role"] in ("land_investor", "multifamily_investor"):
            county = (p.get("markets") or ["Buncombe County NC"])[0].split(" County")[0].split(",")[0]
            prop = fetch_and_store(str(org_id), {"apn": f"{rng.randint(1000, 9999)}-{i:02d}-{rng.randint(1000, 9999)}", "county": county})
            prop_id = prop["id"]
        contact_id = list(contact_ids.values())[i % len(contact_ids)]
        status = "won" if stage == "closed_won" else "active"
        stale = i == 0  # first deal in each org is deliberately stalled
        deal = q1(
            """
            insert into deals (org_id, title, role_context, stage, status, value, score, probability,
              next_action, next_action_due, owner_user_id, source_channel, property_id, primary_contact_id,
              created_at, updated_at)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
              now() - interval '30 days', %s)
            returning id
            """,
            (
                org_id, title, demo["role"], stage, status, value, score, round(score / 100, 2),
                ("Follow up with the client" if demo["role"] == "established_operator" else "Call the seller back") if stale else "Advance to the next stage",
                (date.today() - timedelta(days=1)) if stale else date.today() + timedelta(days=2),
                user_id, channel, prop_id, contact_id,
                (date.today() - timedelta(days=9)) if stale else date.today(),
            ),
        )
        execute(
            "insert into activities (org_id, deal_id, type, summary, created_by) values (%s, %s, 'note', 'Deal seeded for demo', %s)",
            (org_id, deal["id"], user_id),
        )
        if stage in ("contract", "due_diligence"):
            execute(
                "insert into tasks (org_id, deal_id, title, due_date, assigned_user_id, source) values (%s, %s, %s, current_date, %s, 'automation')",
                (org_id, deal["id"], "Confirm proposal follow-up" if demo["role"] == "established_operator" else "Confirm title order", user_id),
            )
    name, channel = demo["campaign"]
    execute(
        "insert into campaigns (org_id, channel, name, status, stats) values (%s, %s, %s, 'active', %s)",
        (org_id, channel, name, jsonb({"sent": 1200, "responses": 31})),
    )
    if demo.get("sample_finding"):
        from app.services.memory import upsert_fact
        upsert_fact(str(org_id), "annual_revenue", {"value": 12400000, "employees": 48, "industry": "professional services"}, "sample.company", 0.9)
        upsert_fact(
            str(org_id),
            "sample_funnel_finding",
            {
                "finding": (
                    "Collections fell while ad spend stayed stable. Mobile qualified applications dropped after "
                    "a funnel release. Estimated $40,000 to $65,000 monthly collection potential."
                ),
                "constraint": "mobile_funnel_dropoff",
                "impact_low": 40000,
                "impact_high": 65000,
            },
            "sample.funnel",
            0.7,
        )
    snapshot_org(str(org_id))
    evaluate_org(str(org_id))
    build_briefing(str(org_id), str(user_id))
    print(f"seeded  {demo['org']} ({demo['role']}) -> {demo['email']} / {PASSWORD}")


def main():
    for demo in DEMOS:
        seed_one(demo)
    print("demo seed complete")


if __name__ == "__main__":
    main()
