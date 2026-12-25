"""Google Ads: campaign catalog and cost/conversion metrics via GAQL search."""
from __future__ import annotations

import os

from fastapi import HTTPException

from .common import as_float, bearer, next_cursor, record, token_of
from .http import request_json

API = "https://googleads.googleapis.com/v17"


def fetch_google_ads_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    developer = creds.get("developer_token") or os.environ.get("GOOGLE_ADS_DEVELOPER_TOKEN") or ""
    customer_id = str(creds.get("customer_id") or creds.get("login_customer_id") or "").replace("-", "")
    if not developer:
        raise HTTPException(400, "Google Ads developer token is not configured. Set GOOGLE_ADS_DEVELOPER_TOKEN.")
    headers = bearer(token, {"developer-token": developer, "Content-Type": "application/json"})
    if creds.get("login_customer_id"):
        headers["login-customer-id"] = str(creds["login_customer_id"]).replace("-", "")
    if not customer_id:
        customers = request_json("GET", f"{API}/customers:listAccessibleCustomers", headers=headers)
        names = customers.get("resourceNames") or []
        if not names:
            return [], next_cursor("google_ads", cursor)
        customer_id = names[0].split("/")[-1]
    query = """
        SELECT campaign.id, campaign.name, campaign.status, campaign.advertising_channel_type,
               metrics.cost_micros, metrics.impressions, metrics.clicks, metrics.conversions,
               metrics.conversions_value, segments.date
        FROM campaign
        WHERE segments.date DURING LAST_30_DAYS
    """
    body = request_json(
        "POST",
        f"{API}/customers/{customer_id}/googleAds:search",
        headers=headers,
        json={"query": query, "pageSize": 1000},
    )
    records: list[dict] = []
    seen_campaigns = set()
    max_date = (cursor or {}).get("since")
    for row in body.get("results") or []:
        campaign = row.get("campaign") or {}
        metrics = row.get("metrics") or {}
        segments = row.get("segments") or {}
        cid = str(campaign.get("id") or "")
        if cid and cid not in seen_campaigns:
            seen_campaigns.add(cid)
            records.append(record("campaign", cid, {
                "name": campaign.get("name"),
                "status": campaign.get("status"),
                "channel": campaign.get("advertisingChannelType") or campaign.get("advertising_channel_type"),
                "customer_id": customer_id,
            }))
        spend = as_float(metrics.get("costMicros") or metrics.get("cost_micros")) / 1_000_000.0
        date = segments.get("date")
        records.append(record("insight", f"{cid}:{date}", {
            "campaign_id": cid,
            "campaign_name": campaign.get("name"),
            "spend": spend,
            "amount": spend,
            "impressions": as_float(metrics.get("impressions")),
            "clicks": as_float(metrics.get("clicks")),
            "conversions": as_float(metrics.get("conversions")),
            "conversion_value": as_float(metrics.get("conversionsValue") or metrics.get("conversions_value")),
            "date": date,
            "customer_id": customer_id,
        }))
        if date:
            max_date = max(str(max_date or ""), str(date))
    return records, next_cursor("google_ads", cursor, customer_id=customer_id, since=max_date)
