"""Capability registry. Status is derived from real configuration, never simulated auth."""
from __future__ import annotations

from ..config import get_settings
from ..db import q, q1, jsonb

CATALOG = [
    {"provider": "dealflow_pipeline", "display_name": "Company records", "category": "Core data",
     "capabilities": ["read", "write", "monitor", "verify"]},
    {"provider": "knowledge", "display_name": "Company knowledge & SOPs", "category": "Knowledge",
     "capabilities": ["read", "write"]},
    {"provider": "anthropic", "display_name": "Reasoning model", "category": "Intelligence",
     "capabilities": ["execute"]},
    {"provider": "gohighlevel", "display_name": "GoHighLevel", "category": "CRM",
     "capabilities": ["read", "write", "monitor"]},
    {"provider": "hubspot", "display_name": "HubSpot", "category": "CRM",
     "capabilities": ["read", "write", "monitor"]},
    {"provider": "salesforce", "display_name": "Salesforce", "category": "CRM",
     "capabilities": ["read", "write", "monitor"]},
    {"provider": "pipedrive", "display_name": "Pipedrive", "category": "CRM",
     "capabilities": ["read", "write"]},
    {"provider": "close", "display_name": "Close", "category": "CRM",
     "capabilities": ["read", "write"]},
    {"provider": "gmail", "display_name": "Gmail", "category": "Email",
     "capabilities": ["read", "write"]},
    {"provider": "outlook", "display_name": "Outlook", "category": "Email",
     "capabilities": ["read", "write"]},
    {"provider": "slack", "display_name": "Slack", "category": "Communications",
     "capabilities": ["read", "write"]},
    {"provider": "whatsapp_business", "display_name": "WhatsApp Business", "category": "Communications",
     "capabilities": ["read", "write"]},
    {"provider": "teams", "display_name": "Microsoft Teams", "category": "Communications",
     "capabilities": ["read", "write"]},
    {"provider": "twilio", "display_name": "Twilio", "category": "Voice",
     "capabilities": ["write", "execute"]},
    {"provider": "quickbooks", "display_name": "QuickBooks", "category": "Finance",
     "capabilities": ["read"]},
    {"provider": "xero", "display_name": "Xero", "category": "Finance",
     "capabilities": ["read"]},
    {"provider": "stripe", "display_name": "Stripe", "category": "Finance",
     "capabilities": ["read", "write"]},
    {"provider": "whop", "display_name": "Whop", "category": "Finance",
     "capabilities": ["read"]},
    {"provider": "meta_ads", "display_name": "Meta Ads", "category": "Advertising",
     "capabilities": ["read", "monitor"]},
    {"provider": "google_ads", "display_name": "Google Ads", "category": "Advertising",
     "capabilities": ["read", "monitor"]},
    {"provider": "ga4", "display_name": "Google Analytics 4", "category": "Analytics",
     "capabilities": ["read"]},
    {"provider": "shopify", "display_name": "Shopify", "category": "Commerce",
     "capabilities": ["read"]},
    {"provider": "servicetitan", "display_name": "ServiceTitan", "category": "Trades",
     "capabilities": ["read"]},
    {"provider": "jobber", "display_name": "Jobber", "category": "Trades",
     "capabilities": ["read"]},
    {"provider": "calendly", "display_name": "Calendly", "category": "Scheduling",
     "capabilities": ["read"]},
    {"provider": "google_calendar", "display_name": "Google Calendar", "category": "Scheduling",
     "capabilities": ["read", "write"]},
    {"provider": "notion", "display_name": "Notion", "category": "Knowledge",
     "capabilities": ["read"]},
    {"provider": "google_drive", "display_name": "Google Drive", "category": "Knowledge",
     "capabilities": ["read"]},
    {"provider": "datatree", "display_name": "Land investing skill pack (DataTree)", "category": "Industry skill pack",
     "capabilities": ["read"]},
]


def _runtime_status(provider: str) -> dict:
    s = get_settings()
    if provider == "dealflow_pipeline":
        return {"status": "connected", "data_mode": "live", "health": "healthy",
                "detail": "Live company records, contacts, tasks, and confirmed writes."}
    if provider == "knowledge":
        return {"status": "connected", "data_mode": "live", "health": "healthy",
                "detail": "Role playbooks and organization SOPs."}
    if provider == "anthropic":
        live = bool(s.anthropic_api_key) and not s.ai_mock
        return {
            "status": "connected" if live else "fallback",
            "data_mode": "live" if live else "sample",
            "health": "healthy" if live else "degraded",
            "detail": "Live model connected." if live else "No model key; deterministic grounded fallback is active.",
        }
    if provider == "datatree":
        if s.datatree_mock or not s.datatree_api_key:
            return {"status": "fallback", "data_mode": "sample", "health": "degraded",
                    "detail": "Fixture comps. Not a live DataTree connection."}
        return {"status": "connected", "data_mode": "live", "health": "healthy",
                "detail": "Live parcel and comps connector."}
    if provider == "twilio":
        from .telephony import is_mock as telephony_is_mock
        if telephony_is_mock():
            return {"status": "fallback", "data_mode": "sample", "health": "degraded",
                    "detail": "Telephony mock is on. Outbound SMS and voice are not live."}
        return {"status": "connected", "data_mode": "live", "health": "healthy",
                "detail": "Twilio credentials present. Sends still require approval and consent."}
    if provider == "stripe":
        if not s.stripe_secret_key:
            return {"status": "not_connected", "data_mode": "none", "health": "unknown",
                    "detail": "Stripe keys are not configured."}
        return {"status": "connected", "data_mode": "live", "health": "healthy",
                "detail": "Stripe billing configured."}
    return {"status": "not_connected", "data_mode": "none", "health": "unknown",
            "detail": "No authorized connection. DealFlow will not simulate authentication."}


def sync_registry(org_id: str) -> list[dict]:
    for item in CATALOG:
        runtime = _runtime_status(item["provider"])
        q1(
            """
            insert into connections (org_id, provider, display_name, category, status, data_mode,
                                     capabilities, permissions, health, last_sync_at, last_error)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, now(), %s)
            on conflict (org_id, provider) do update set
              display_name = excluded.display_name,
              category = excluded.category,
              status = excluded.status,
              data_mode = excluded.data_mode,
              capabilities = excluded.capabilities,
              health = excluded.health,
              last_sync_at = now(),
              last_error = excluded.last_error
            returning id
            """,
            (
                org_id, item["provider"], item["display_name"], item["category"],
                runtime["status"], runtime["data_mode"], jsonb(item["capabilities"]),
                jsonb({"read": "read" in item["capabilities"], "write": "write" in item["capabilities"]}),
                runtime["health"],
                None if runtime["status"] != "not_connected" else runtime["detail"],
            ),
        )
    return list_connections(org_id)


def list_connections(org_id: str) -> list[dict]:
    rows = q("select * from connections where org_id = %s order by category, display_name", (org_id,))
    catalog = {c["provider"]: c for c in CATALOG}
    out = []
    for row in rows:
        runtime = _runtime_status(row["provider"])
        item = dict(row)
        item["detail"] = runtime["detail"]
        item["read_only_until_approval"] = "write" in (catalog.get(row["provider"], {}).get("capabilities") or [])
        out.append(item)
    return out


def workspace_data_mode(org_id: str) -> str:
    imported = q1("select count(*) as n from source_records where org_id = %s", (org_id,))
    if imported and int(imported["n"]) > 0:
        live = q1(
            "select count(*) as n from connections where org_id = %s and status = 'connected' and data_mode = 'live'",
            (org_id,),
        )
        return "live" if live and int(live["n"]) > 0 else "imported"
    demo = q1(
        "select email from users where org_id = %s and email like %s limit 1",
        (org_id, "demo%@dealflow.app"),
    )
    return "sample" if demo else "live"
