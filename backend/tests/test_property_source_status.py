"""Property-detail, environmental, map, and deal property source-status tests.

Verifies live mode never silently falls back to simulated or inferred values,
reports unavailable with clear next-step guidance when vendor coverage is
missing, and propagates explicit source status through API routes.
"""
import os
import sys
import pathlib
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

os.environ.setdefault("DATATREE_MOCK", "true")

from app.auth import CurrentUser
from app.routes import deals as deals_routes
from app.routes import properties as properties_routes
from app.schemas import PropertySearchIn
from app.services import datatree
from app.services.datatree import (
    DataTreeConnector,
    PropertyDataUnavailableError,
    _mock_parcel,
)


def _user() -> CurrentUser:
    return CurrentUser(id="user-1", org_id="org-1", email="ops@example.com", full_name="Ops Lead", role_key="land_investor")


def _live_settings(api_key: str = "") -> SimpleNamespace:
    return SimpleNamespace(
        datatree_mock=False,
        datatree_api_key=api_key,
        datatree_base_url="https://dtapiuat.datatree.com",
    )


def _demo_settings() -> SimpleNamespace:
    return SimpleNamespace(
        datatree_mock=True,
        datatree_api_key="",
        datatree_base_url="https://dtapiuat.datatree.com",
    )


def test_live_search_without_api_key_raises_unavailable(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key=""))
    with pytest.raises(PropertyDataUnavailableError) as exc:
        DataTreeConnector().search({"apn": "1234-56-78", "county": "Buncombe", "state": "NC"})
    assert "unavailable" in exc.value.message.lower()
    assert "DATATREE_API_KEY" in exc.value.next_step


def test_live_search_vendor_failure_does_not_fall_back_to_mock(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key="configured"))
    monkeypatch.setattr(DataTreeConnector, "_live_search", lambda self, params: None)
    with pytest.raises(PropertyDataUnavailableError) as exc:
        DataTreeConnector().search({"apn": "1234-56-78"})
    assert "unavailable" in exc.value.message.lower()
    assert "county assessor" in exc.value.next_step.lower()


def test_normalize_live_rejects_empty_payload_and_does_not_infer_land_use():
    assert DataTreeConnector._normalize_live({"Reports": [{"Data": {}}]}) is None
    normalized = DataTreeConnector._normalize_live(
        {
            "Reports": [
                {
                    "Data": {
                        "APN": "55-66-77",
                        "SitusAddress": {"StreetAddress": "100 Main St", "County": "Travis", "State": "TX"},
                        "OwnerInformation": {"OwnerNames": "Acme Holdings LLC"},
                    }
                }
            ]
        }
    )
    assert normalized is not None
    assert normalized["source"] == "live"
    assert normalized["property_type"] is None
    assert "flood_zone" not in normalized
    assert "wetlands" not in normalized
    assert "slope_flag" not in normalized


def test_live_environmental_reports_unavailable_without_fabricating(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key="configured"))
    live_prop = {
        "id": "prop-live",
        "apn": "55-66-77",
        "datatree_payload": {"source": "live", "raw": {"Reports": []}},
        "flood_zone": None,
        "wetlands": None,
        "slope_flag": None,
        "utilities": {},
    }
    env = DataTreeConnector().environmental(live_prop)
    assert env["source"] == "unavailable"
    assert env["flood_zone"] is None
    assert env["wetlands"] is None
    assert env["slope_flag"] is None
    assert "unavailable" in env["notes"].lower()
    assert "FEMA" in env["next_step"]
    assert "NWI" in env["next_step"]


def test_live_environmental_keeps_missing_fields_null_on_partial_manual_entry(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key="configured"))
    manual_prop = {
        "id": "prop-manual",
        "apn": "88-99-00",
        "datatree_payload": None,
        "flood_zone": "AE",
        "wetlands": None,
        "slope_flag": None,
        "utilities": {},
    }
    env = DataTreeConnector().environmental(manual_prop)
    assert env["source"] == "unverified"
    assert env["flood_zone"] == "AE"
    assert env["wetlands"] is None
    assert env["slope_flag"] is None
    assert "unverified" in env["notes"].lower()
    assert env["next_step"]


def test_live_mode_does_not_treat_demo_seeded_row_as_verified(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key="configured"))
    demo_payload = _mock_parcel("1234-56-78", None, None, "Polk", "FL")
    demo_row = {
        "id": "prop-demo",
        "apn": "1234-56-78",
        "datatree_payload": demo_payload,
        "flood_zone": demo_payload["flood_zone"],
        "wetlands": demo_payload["wetlands"],
        "slope_flag": demo_payload["slope_flag"],
        "utilities": demo_payload["utilities"],
    }
    env = DataTreeConnector().environmental(demo_row)
    assert env["source"] == "demo"
    assert "simulated" in env["notes"].lower()


def test_demo_environmental_is_explicitly_labeled(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _demo_settings())
    prop = {"id": "prop-1", "apn": "1234-56-78", "datatree_payload": {"source": "demo"}}
    env = DataTreeConnector().environmental(prop)
    assert env["source"] == "demo"
    assert "demo data" in env["notes"].lower()
    assert "not verified" in env["notes"].lower()
    assert env["next_step"]


def test_property_search_route_returns_503_when_live_unavailable(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key=""))
    monkeypatch.setattr(datatree, "q1", lambda *args, **kwargs: None)
    with pytest.raises(HTTPException) as exc:
        properties_routes.property_search(PropertySearchIn(apn="1234-56-78"), user=_user())
    assert exc.value.status_code == 503
    assert "unavailable" in exc.value.detail.lower()
    assert "DATATREE_API_KEY" in exc.value.detail


def test_property_refresh_route_does_not_wipe_cache_timestamp_on_live_unavailable(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key=""))
    existing = {
        "id": "prop-1",
        "apn": "1234-56-78",
        "address": "10 Ridge Rd",
        "county": "Buncombe",
        "state": "NC",
    }
    monkeypatch.setattr(properties_routes, "q1", lambda *args, **kwargs: existing)
    execute_calls = []
    monkeypatch.setattr(properties_routes, "execute", lambda *args, **kwargs: execute_calls.append(args))
    with pytest.raises(HTTPException) as exc:
        properties_routes.property_refresh("prop-1", user=_user())
    assert exc.value.status_code == 503
    assert execute_calls == []


def test_property_detail_and_deal_detail_expose_source_status(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key="configured"))
    live_prop = {
        "id": "prop-live",
        "apn": "55-66-77",
        "address": "100 Main St",
        "county": "Travis",
        "state": "TX",
        "owner_name": "Acme Holdings LLC",
        "datatree_payload": {"source": "live", "legal_description": "Lot 4, Block B", "raw": {"Reports": []}},
        "flood_zone": None,
        "wetlands": None,
        "slope_flag": None,
        "utilities": {},
    }
    monkeypatch.setattr(properties_routes, "q1", lambda *args, **kwargs: live_prop)
    monkeypatch.setattr(properties_routes, "q", lambda *args, **kwargs: [])
    detail = properties_routes.property_detail("prop-live", user=_user())
    assert detail["data_source"] == "live"
    assert detail["environmental_source"] == "unavailable"
    assert detail["legal_description"] == "Lot 4, Block B"
    assert "FEMA" in detail["environmental_next_step"]

    deal_row = {"id": "deal-1", "title": "Main St Tract", "property_id": "prop-live", "primary_contact_id": None}
    q1_rows = iter([deal_row, live_prop])
    monkeypatch.setattr(deals_routes, "q1", lambda *args, **kwargs: next(q1_rows))
    monkeypatch.setattr(deals_routes, "q", lambda *args, **kwargs: [])
    deal = deals_routes.get_deal("deal-1", user=_user())
    assert deal["property"]["data_source"] == "live"
    assert deal["property"]["environmental_source"] == "unavailable"
    assert "FEMA" in deal["property"]["environmental_next_step"]


def test_map_hotspots_and_records_reflect_mode(monkeypatch):
    monkeypatch.setattr(properties_routes, "get_settings", lambda: _live_settings(api_key="configured"))
    live_hotspots = properties_routes.map_hotspots(user=_user())
    assert live_hotspots["source"] == "unavailable"
    assert live_hotspots["points"] == []
    assert live_hotspots["next_step"]

    monkeypatch.setattr(properties_routes, "get_settings", lambda: _demo_settings())
    monkeypatch.setattr(
        properties_routes,
        "q",
        lambda *args, **kwargs: [{"county": "Buncombe", "state": "NC", "lat": 35.6, "lng": -82.55}],
    )
    demo_hotspots = properties_routes.map_hotspots(user=_user())
    assert demo_hotspots["source"] == "demo"
    assert len(demo_hotspots["points"]) > 0

    monkeypatch.setattr(
        properties_routes,
        "q",
        lambda *args, **kwargs: [
            {
                "id": "p1",
                "apn": "1",
                "datatree_payload": {"source": "demo"},
            },
            {
                "id": "p2",
                "apn": "2",
                "datatree_payload": {"source": "live", "raw": {}},
            },
        ],
    )
    recs = properties_routes.map_records(user=_user())["records"]
    assert [r["data_source"] for r in recs] == ["demo", "live"]
    assert all("datatree_payload" not in r for r in recs)


def test_incomplete_legacy_raw_payload_is_not_labeled_live():
    incomplete_legacy = {
        "id": "prop-legacy-empty",
        "apn": None,
        "address": None,
        "owner_name": None,
        "lat": 35.6,
        "lng": -82.55,
        "datatree_payload": {"raw": {"Reports": [{"Data": {}}]}},
    }
    source = datatree.property_source(incomplete_legacy)
    assert source["data_source"] == "unverified"
    assert source["data_next_step"]


def test_partial_live_report_preserves_saved_non_demo_fields(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key="configured"))
    monkeypatch.setattr(
        DataTreeConnector,
        "_live_search",
        lambda self, params: {
            "apn": None,
            "address": "100 Main St",
            "city": None,
            "state": None,
            "zip": None,
            "county": None,
            "lat": None,
            "lng": None,
            "acreage": None,
            "property_type": None,
            "owner_name": "Updated Owner LLC",
            "owner_mailing_address": None,
            "assessed_value": None,
            "last_sale_price": None,
            "last_sale_date": None,
            "legal_description": None,
            "source": "live",
            "raw": {"Reports": [{"Data": {"OwnerInformation": {"OwnerNames": "Updated Owner LLC"}}}]},
        },
    )
    existing_live = {
        "id": "prop-live",
        "apn": "55-66-77",
        "address": "100 Main St",
        "city": "Austin",
        "state": "TX",
        "zip": "78701",
        "county": "Travis",
        "lat": 30.27,
        "lng": -97.74,
        "acreage": 5.0,
        "property_type": "Residential",
        "flood_zone": None,
        "wetlands": None,
        "slope_flag": None,
        "utilities": {},
        "last_sale_price": 120000,
        "last_sale_date": "2024-01-15",
        "assessed_value": 100000,
        "owner_name": "Old Owner LLC",
        "owner_mailing_address": "PO Box 1",
        "datatree_payload": {"source": "live", "raw": {}},
    }
    captured = {}

    def fake_q1(sql, params):
        if sql.strip().startswith("select * from properties"):
            return existing_live
        captured["sql"] = sql
        captured["params"] = params
        return existing_live

    monkeypatch.setattr(datatree, "q1", fake_q1)
    datatree.fetch_and_store("org-1", {"apn": "55-66-77"}, force_refresh=True)
    # apn (0), lat (6), lng (7), updated owner_name (18), cleared owner_mailing_address (19)
    assert captured["params"][6] == 30.27
    assert captured["params"][7] == -97.74
    assert captured["params"][18] == "Updated Owner LLC"
    assert captured["params"][19] is None


def test_address_only_refresh_updates_existing_property_in_place(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key="configured"))
    monkeypatch.setattr(
        DataTreeConnector,
        "_live_search",
        lambda self, params: {
            "apn": None,
            "address": "100 Main St",
            "city": "Austin",
            "state": "TX",
            "zip": "78701",
            "county": "Travis",
            "lat": 30.27,
            "lng": -97.74,
            "acreage": 5.0,
            "property_type": None,
            "owner_name": "Acme Holdings LLC",
            "owner_mailing_address": None,
            "assessed_value": 100000,
            "last_sale_price": None,
            "last_sale_date": None,
            "legal_description": None,
            "source": "live",
            "raw": {"Reports": [{"Data": {"OwnerInformation": {"OwnerNames": "Acme Holdings LLC"}}}]},
        },
    )
    existing_row = {
        "id": "prop-addr-only",
        "apn": None,
        "address": "100 Main St",
        "county": "Travis",
        "state": "TX",
        "datatree_payload": None,
    }
    captured = {}

    def fake_q1(sql, params):
        if sql.strip().startswith("select * from properties where id = %s"):
            return existing_row
        captured["sql"] = sql.strip()
        captured["params"] = params
        return existing_row

    monkeypatch.setattr(datatree, "q1", fake_q1)
    datatree.fetch_and_store(
        "org-1",
        {"apn": None, "address": "100 Main St", "county": "Travis", "state": "TX"},
        force_refresh=True,
        property_id="prop-addr-only",
    )
    assert captured["sql"].startswith("update properties set")
    assert captured["params"][-2] == "prop-addr-only"


def test_property_refresh_uses_updated_property_id_for_deals(monkeypatch):
    monkeypatch.setattr(datatree, "get_settings", lambda: _live_settings(api_key="configured"))
    original = {"id": "prop-addr-only", "apn": None, "address": "100 Main St", "county": "Travis", "state": "TX"}
    matched_by_apn = {
        "id": "prop-matched-apn",
        "apn": "55-66-77",
        "address": "100 Main St",
        "county": "Travis",
        "state": "TX",
        "datatree_payload": {"source": "live", "raw": {}},
    }
    monkeypatch.setattr(properties_routes, "q1", lambda *args, **kwargs: original)
    monkeypatch.setattr(properties_routes, "fetch_and_store", lambda *args, **kwargs: matched_by_apn)
    queried_deal_ids = []

    def fake_q(sql, params):
        queried_deal_ids.append(params[0])
        return [{"id": "deal-for-matched", "title": "Matched Deal", "stage": "analysis"}]

    monkeypatch.setattr(properties_routes, "q", fake_q)
    refreshed = properties_routes.property_refresh("prop-addr-only", user=_user())
    assert refreshed["id"] == "prop-matched-apn"
    assert queried_deal_ids == ["prop-matched-apn"]
