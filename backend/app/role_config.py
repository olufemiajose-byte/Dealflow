"""Role configuration resolution.

One codebase. Configuration, not generation. This module loads the versioned
role_configs.json and turns a role choice into the module flags an account
carries. Re-flagging a user from one role to another flips flags with no data
loss; nothing here ever touches deal, contact, or property rows.
"""
import json
import pathlib
from functools import lru_cache
from typing import Any

CONFIG_PATH = pathlib.Path(__file__).parent / "role_configs.json"


@lru_cache
def load_configs() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text())


def all_roles() -> dict[str, Any]:
    return load_configs()["roles"]


def get_role(role_key: str) -> dict[str, Any]:
    roles = all_roles()
    return roles.get(role_key) or roles["established_operator"]


def resolve_module_flags(role_key: str, secondary_roles: list[str] | None = None) -> dict[str, Any]:
    """Build the account's module flag set from a primary role and any
    secondary flags (hybrid support: an agent who also flips gets the union).
    """
    cfg = load_configs()
    role = get_role(role_key)
    modules: set[str] = set()
    for pillar in role["pillars"].values():
        modules.update(pillar.get("modules", []))
    for sec in secondary_roles or []:
        sec_role = cfg["roles"].get(sec)
        if sec_role:
            for pillar in sec_role["pillars"].values():
                modules.update(pillar.get("modules", []))
    return {
        "config_version": cfg["version"],
        "role_key": role_key,
        "secondary_roles": secondary_roles or [],
        "modules": sorted(modules),
        "pillars": role["pillars"],
        "pillar_order": cfg["pillar_order"],
        "pipeline_stages": role["pipeline_stages"],
        "stage_labels": role["stage_labels"],
        "dashboard_widgets": role["dashboard_widgets"],
        "kpis": role["kpis"],
        "doc_templates": role["doc_templates"],
        "calculators": role["calculators"],
        "vocabulary": role.get("vocabulary", {}),
        "tier": role.get("tier", "light"),
        "capital_tracking": role.get("capital_tracking", False),
        "label": role["label"],
    }


def watch_rules_for(role_key: str) -> list[dict[str, Any]]:
    return get_role(role_key).get("watch_rules", [])


def stage_checklist(role_key: str, stage: str) -> list[str]:
    return get_role(role_key).get("stage_checklists", {}).get(stage, [])
