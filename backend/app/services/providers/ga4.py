"""GA4 Data API: sessions, conversions, and landing-page drop-off."""
from __future__ import annotations

from fastapi import HTTPException

from .common import as_float, bearer, next_cursor, record, token_of
from .http import request_json

ADMIN = "https://analyticsadmin.googleapis.com/v1beta"
DATA = "https://analyticsdata.googleapis.com/v1beta"


def _metric(row: dict, index: int) -> float:
    values = row.get("metricValues") or []
    if index >= len(values):
        return 0.0
    return as_float((values[index] or {}).get("value"))


def _dim(row: dict, index: int) -> str:
    values = row.get("dimensionValues") or []
    if index >= len(values):
        return ""
    return str((values[index] or {}).get("value") or "")


def fetch_ga4_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    headers = bearer(token)
    property_id = str(creds.get("property_id") or creds.get("ga4_property_id") or "")
    records: list[dict] = []
    if not property_id:
        accounts = request_json("GET", f"{ADMIN}/accountSummaries", headers=headers)
        for account in accounts.get("accountSummaries") or []:
            for prop in account.get("propertySummaries") or []:
                pid = str(prop.get("property") or "").split("/")[-1]
                records.append(record("property", pid, {
                    "display_name": prop.get("displayName"),
                    "account": account.get("displayName"),
                }))
                if not property_id:
                    property_id = pid
    if not property_id:
        raise HTTPException(409, "GA4 property id is missing. Reconnect and select a property.")
    report = request_json(
        "POST",
        f"{DATA}/properties/{property_id}:runReport",
        headers=headers,
        json={
            "dateRanges": [{"startDate": "30daysAgo", "endDate": "today"}],
            "dimensions": [{"name": "date"}, {"name": "deviceCategory"}, {"name": "landingPage"}],
            "metrics": [
                {"name": "sessions"},
                {"name": "conversions"},
                {"name": "engagedSessions"},
                {"name": "bounceRate"},
                {"name": "userEngagementDuration"},
            ],
            "limit": 10000,
        },
    )
    sessions_total = 0.0
    conversions_total = 0.0
    mobile_sessions = 0.0
    mobile_conversions = 0.0
    for row in report.get("rows") or []:
        date = _dim(row, 0)
        device = _dim(row, 1)
        landing = _dim(row, 2)
        sessions = _metric(row, 0)
        conversions = _metric(row, 1)
        engaged = _metric(row, 2)
        bounce = _metric(row, 3)
        sessions_total += sessions
        conversions_total += conversions
        if device.lower() == "mobile":
            mobile_sessions += sessions
            mobile_conversions += conversions
        records.append(record("analytics", f"{property_id}:{date}:{device}:{landing}", {
            "property_id": property_id,
            "date": date,
            "device": device,
            "landing_page": landing,
            "sessions": sessions,
            "conversions": conversions,
            "engaged_sessions": engaged,
            "bounce_rate": bounce,
            "dropoff": round(1 - (engaged / sessions), 4) if sessions else None,
            "applications": conversions,
        }))
    records.append(record("funnel", f"ga4:{property_id}:summary", {
        "property_id": property_id,
        "sessions": sessions_total,
        "conversions": conversions_total,
        "mobile_sessions": mobile_sessions,
        "mobile_conversions": mobile_conversions,
        "ga4_applications": conversions_total,
        "applications": conversions_total,
    }))
    return records, next_cursor("ga4", cursor, property_id=property_id)
