"""DataTree connector: mock fixtures are deterministic and complete; the live
integration test runs only when a real key is present."""
import os
import sys
import pathlib
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

os.environ.setdefault("DATATREE_MOCK", "true")

from app.services import datatree, underwriter
from app.services.datatree import DataTreeConnector, _mock_parcel


def test_mock_parcel_is_deterministic():
    a = _mock_parcel("9999-11-22", None, None, "Buncombe", "NC")
    b = _mock_parcel("9999-11-22", None, None, "Buncombe", "NC")
    assert a == b
    c = _mock_parcel("9999-11-23", None, None, "Buncombe", "NC")
    assert c != a


def test_mock_parcel_shape():
    p = _mock_parcel("1234-56-78", "10 Ridge Rd", "Jane Owner", "Travis", "TX")
    for field in ("apn", "address", "county", "state", "lat", "lng", "acreage",
                  "owner_name", "owner_mailing_address", "assessed_value",
                  "flood_zone", "utilities", "legal_description"):
        assert p.get(field) is not None, field
    assert p["address"] == "10 Ridge Rd"
    assert p["owner_name"] == "Jane Owner"


def test_comps_normalized_for_underwriter():
    prop = _mock_parcel("1234-56-78", None, None, "Polk", "FL")
    comps = DataTreeConnector().comps(prop)
    assert len(comps) >= 4
    for c in comps:
        assert c["status"] in ("sold", "for_sale")
        assert c["price_per_acre"] > 0
        assert c["days_on_market"] > 0


@pytest.mark.parametrize("api_key", ["", "configured"])
def test_live_comps_do_not_use_fixtures(monkeypatch, api_key):
    settings = SimpleNamespace(datatree_mock=False, datatree_api_key=api_key)
    monkeypatch.setattr(datatree, "get_settings", lambda: settings)
    assert DataTreeConnector().comps({"apn": "1234-56-78"}) == []


@pytest.mark.parametrize("demo", [True, False])
def test_land_underwriting_reports_comps_source(monkeypatch, demo):
    settings = SimpleNamespace(datatree_mock=demo, datatree_api_key="")
    monkeypatch.setattr(datatree, "get_settings", lambda: settings)
    monkeypatch.setattr(underwriter, "ai_available", lambda: False)
    rows = iter([
        {"title": "Test parcel", "property_id": "parcel"},
        {"role_key": "land_investor"},
        _mock_parcel("1234-56-78", None, None, "Polk", "FL"),
    ])
    monkeypatch.setattr(underwriter, "q1", lambda *_: next(rows))
    result = underwriter.underwrite_deal("org", "user", "deal", None, {})
    if demo:
        assert result["comps_source"] == "demo"
        assert result["comps"]
    else:
        assert "Live comparable sales are unavailable" in result["error"]
        assert "recommended_offer" not in result


@pytest.mark.skipif(
    not os.environ.get("DATATREE_API_KEY") or os.environ.get("DATATREE_MOCK", "true").lower() == "true",
    reason="live DataTree test needs DATATREE_API_KEY and DATATREE_MOCK=false",
)
def test_live_search():
    connector = DataTreeConnector()
    result = connector.search({"address": "1600 Pennsylvania Ave, Washington, DC"})
    assert result.get("apn") or result.get("address")
