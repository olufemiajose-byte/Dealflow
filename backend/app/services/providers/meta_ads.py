"""Meta Ads: campaigns, ad sets, and spend/impressions/clicks/conversions insights."""
from __future__ import annotations

from .common import as_float, bearer, next_cursor, record, token_of
from .http import MAX_PAGES, request_json

GRAPH = "https://graph.facebook.com/v19.0"
PAGE_SIZE = 100


def _paginate(token: str, url: str, params: dict | None = None) -> list[dict]:
    rows: list[dict] = []
    next_url = url
    query = dict(params or {})
    query.setdefault("limit", PAGE_SIZE)
    query["access_token"] = token
    for _ in range(MAX_PAGES):
        body = request_json("GET", next_url, params=query if next_url == url else None)
        rows.extend(body.get("data") or [])
        paging = body.get("paging") or {}
        nxt = paging.get("next")
        if not nxt:
            break
        next_url = nxt
        query = None
    return rows


def fetch_meta_ads_records(creds: dict, cursor: dict | None = None) -> tuple[list[dict], dict]:
    token = token_of(creds)
    if not token:
        return [], cursor or {}
    cursor = dict(cursor or {})
    records: list[dict] = []
    accounts = _paginate(token, f"{GRAPH}/me/adaccounts", {"fields": "id,name,account_status,currency"})
    account_ids = [a.get("id") for a in accounts if a.get("id")]
    if creds.get("ad_account_id"):
        account_ids = [creds["ad_account_id"] if str(creds["ad_account_id"]).startswith("act_") else f"act_{creds['ad_account_id']}"]
    for account in accounts:
        records.append(record("ad_account", account.get("id"), {
            "name": account.get("name"),
            "status": account.get("account_status"),
            "currency": account.get("currency"),
        }))
    since = cursor.get("since")
    for account_id in account_ids:
        campaigns = _paginate(token, f"{GRAPH}/{account_id}/campaigns", {
            "fields": "id,name,status,objective,daily_budget,lifetime_budget,updated_time",
        })
        for item in campaigns:
            records.append(record("campaign", item.get("id"), {
                "name": item.get("name"),
                "status": item.get("status"),
                "objective": item.get("objective"),
                "daily_budget": as_float(item.get("daily_budget")) / 100.0 if item.get("daily_budget") else None,
                "account_id": account_id,
                "updated_time": item.get("updated_time"),
            }))
        adsets = _paginate(token, f"{GRAPH}/{account_id}/adsets", {
            "fields": "id,name,status,campaign_id,daily_budget,lifetime_budget,updated_time",
        })
        for item in adsets:
            records.append(record("ad_set", item.get("id"), {
                "name": item.get("name"),
                "status": item.get("status"),
                "campaign_id": item.get("campaign_id"),
                "daily_budget": as_float(item.get("daily_budget")) / 100.0 if item.get("daily_budget") else None,
                "account_id": account_id,
            }))
        insight_params = {
            "fields": "campaign_id,campaign_name,adset_id,spend,impressions,clicks,actions,ctr,cpc,date_start,date_stop",
            "level": "adset",
            "time_increment": 1,
            "limit": PAGE_SIZE,
        }
        if since:
            insight_params["time_range"] = {"since": since, "until": cursor.get("until") or since}
        insights = _paginate(token, f"{GRAPH}/{account_id}/insights", insight_params)
        max_date = since
        for item in insights:
            conversions = 0.0
            for action in item.get("actions") or []:
                if str(action.get("action_type") or "") in {"purchase", "offsite_conversion.fb_pixel_purchase", "lead", "complete_registration"}:
                    conversions += as_float(action.get("value"))
            spend = as_float(item.get("spend"))
            records.append(record("insight", f"{item.get('adset_id') or item.get('campaign_id')}:{item.get('date_start')}", {
                "campaign_id": item.get("campaign_id"),
                "campaign_name": item.get("campaign_name"),
                "adset_id": item.get("adset_id"),
                "spend": spend,
                "amount": spend,
                "impressions": as_float(item.get("impressions")),
                "clicks": as_float(item.get("clicks")),
                "conversions": conversions,
                "ctr": as_float(item.get("ctr")),
                "cpc": as_float(item.get("cpc")),
                "date": item.get("date_start"),
                "account_id": account_id,
            }))
            if item.get("date_start"):
                max_date = max(str(max_date or ""), str(item.get("date_start")))
        cursor["since"] = max_date
    return records, next_cursor("meta_ads", cursor, since=cursor.get("since"))
