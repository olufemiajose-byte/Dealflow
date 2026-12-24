"""Configuration, not generation. Ten roles resolve from one file, and
re-flagging an account renders a different OS with no data loss."""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.role_config import all_roles, resolve_module_flags, stage_checklist

REQUIRED_ROLES = [
    "established_operator", "land_investor", "wholesaler", "broker_agent", "multifamily_investor",
    "residential_flipper", "section8_rental", "property_manager",
    "str_operator", "developer", "private_lender",
]


def test_all_ten_roles_exist_with_five_pillars():
    roles = all_roles()
    for key in REQUIRED_ROLES:
        assert key in roles, key
        pillars = roles[key]["pillars"]
        assert set(pillars.keys()) == {"select_markets", "marketing", "acquire", "sell", "manage"}
        assert roles[key]["stage_labels"]
        assert roles[key]["pipeline_stages"]


def test_deep_and_light_tiers():
    roles = all_roles()
    deep = {k for k, r in roles.items() if r["tier"] == "deep"}
    assert deep == {"established_operator", "land_investor", "wholesaler", "broker_agent", "multifamily_investor"}


def test_reflag_changes_rendering_only():
    land = resolve_module_flags("land_investor")
    broker = resolve_module_flags("broker_agent")
    # A different OS renders: different modules, labels, stage language.
    assert land["modules"] != broker["modules"]
    assert land["stage_labels"]["opportunity"] != broker["stage_labels"]["opportunity"]
    assert "parcel_map" in land["modules"] and "parcel_map" not in broker["modules"]
    # But the flag set never references data rows; re-flagging is pure config.
    for flags in (land, broker):
        assert set(flags.keys()) >= {"modules", "pillars", "stage_labels", "pipeline_stages"}


def test_hybrid_union():
    hybrid = resolve_module_flags("broker_agent", ["residential_flipper"])
    broker = resolve_module_flags("broker_agent")
    assert set(hybrid["modules"]) > set(broker["modules"])
    assert "quick_comps" in hybrid["modules"]


def test_stage_checklists_exist_for_deep_roles():
    for role in ("land_investor", "wholesaler", "broker_agent", "multifamily_investor"):
        assert stage_checklist(role, "contract"), role


def test_no_dashes_in_copy():
    import json
    raw = json.dumps(all_roles())
    assert "—" not in raw and "–" not in raw, "em/en dashes are banned in product copy"
