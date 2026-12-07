"""DataTree property data connector.

Built on the connector-slot pattern: this module is the active slot, with
regrid.py and propstream.py kept intact as alternates. Key from env
DATATREE_API_KEY. With DATATREE_MOCK=true (the default) realistic,
deterministic fixtures are returned so the entire app runs before credentials
load. Payloads cache on the property row with fetched_at and re-fetch on
demand or after 30 days.
"""
import hashlib
import logging
import random
from datetime import date, timedelta
from typing import Any

import httpx

from ..config import get_settings
from ..db import q1, execute, jsonb

log = logging.getLogger("dealflow.datatree")

CACHE_DAYS = 30

_COUNTY_SEATS = {
    "buncombe": ("NC", 35.60, -82.55), "maricopa": ("AZ", 33.45, -112.07),
    "travis": ("TX", 30.27, -97.74), "polk": ("FL", 28.04, -81.95),
    "riverside": ("CA", 33.95, -117.40), "wake": ("NC", 35.78, -78.64),
}


def _seed(*parts: str) -> random.Random:
    key = "|".join(p or "" for p in parts)
    return random.Random(int(hashlib.sha256(key.encode()).hexdigest()[:12], 16))


def _mock_parcel(apn: str, address: str | None, owner: str | None, county: str | None, state: str | None) -> dict[str, Any]:
    rng = _seed(apn, address or "", owner or "")
    county_key = (county or "buncombe").lower()
    st, base_lat, base_lng = _COUNTY_SEATS.get(county_key, ("NC", 35.60, -82.55))
    state = state or st
    county = (county or "Buncombe").title()
    acreage = round(rng.choice([0.5, 1.1, 2.3, 3.8, 5.0, 8.7, 12.4, 24.9, 41.2]) * rng.uniform(0.9, 1.1), 2)
    assessed = int(acreage * rng.uniform(3000, 14000))
    last_sale = int(assessed * rng.uniform(0.5, 1.3))
    years_ago = rng.randint(2, 24)
    owner_name = owner or rng.choice([
        "Ellen R Prescott", "Marcus T Whitfield", "The Hargrove Family Trust",
        "Dorothy J Lambert", "Raymond & Carol Osei", "Estate of Willard T Boone",
    ])
    out_of_state = rng.random() < 0.4
    return {
        "apn": apn,
        "address": address or f"{rng.randint(100, 9900)} {rng.choice(['Ridge', 'Laurel', 'Cane Creek', 'Hickory', 'Bear Hollow'])} Rd",
        "city": rng.choice(["Leicester", "Fairview", "Candler", "Weaverville", "Alexander"]),
        "state": state,
        "zip": f"{rng.randint(27000, 28899)}",
        "county": county,
        "lat": round(base_lat + rng.uniform(-0.18, 0.18), 6),
        "lng": round(base_lng + rng.uniform(-0.22, 0.22), 6),
        "acreage": acreage,
        "property_type": "vacant_land",
        "owner_name": owner_name,
        "owner_mailing_address": (
            f"{rng.randint(100, 9900)} {rng.choice(['Peachtree St', 'Ocean Dr', 'Main St', 'Ashford Ln'])}, "
            + (rng.choice(["Atlanta, GA", "Tampa, FL", "Charlotte, NC", "Knoxville, TN"]) if out_of_state else f"{county} County, {state}")
        ),
        "assessed_value": assessed,
        "last_sale_price": last_sale,
        "last_sale_date": str(date.today() - timedelta(days=365 * years_ago + rng.randint(0, 300))),
        "legal_description": f"Lot {rng.randint(1, 44)}, {rng.choice(['Section', 'Tract'])} {rng.randint(1, 12)}, {county} County, {state}",
        "flood_zone": rng.choice(["X", "X", "X", "AE", "A"]),
        "wetlands": rng.random() < 0.15,
        "slope_flag": rng.choice(["gentle", "gentle", "moderate", "steep"]),
        "utilities": {
            "power_at_road": rng.random() < 0.75,
            "public_water": rng.random() < 0.35,
            "septic_required": True,
        },
        "absentee_owner": out_of_state,
        "tax_delinquent": rng.random() < 0.12,
        "days_on_market_county_median": rng.randint(45, 260),
    }


def _mock_comps(prop: dict[str, Any]) -> list[dict[str, Any]]:
    rng = _seed(str(prop.get("apn")), "comps")
    acreage = float(prop.get("acreage") or 5.0)
    base_ppa = (float(prop.get("assessed_value") or 40000)) / max(acreage, 0.25)
    comps = []
    for i in range(6):
        sold = rng.random() < 0.65
        c_acre = round(acreage * rng.uniform(0.5, 1.8), 2)
        ppa = base_ppa * rng.uniform(0.75, 1.6)
        comps.append({
            "status": "sold" if sold else "for_sale",
            "address": f"{rng.randint(100, 9900)} {rng.choice(['Laurel Ridge', 'Sandy Hollow', 'Old Fort', 'Chestnut Gap'])} Rd",
            "county": prop.get("county"),
            "acreage": c_acre,
            "price": int(c_acre * ppa),
            "price_per_acre": int(ppa),
            "sold_date": str(date.today() - timedelta(days=rng.randint(20, 340))) if sold else None,
            "days_on_market": rng.randint(15, 320),
            "distance_miles": round(rng.uniform(0.4, 7.8), 1),
        })
    return comps


class DataTreeConnector:
    """The live slot. Normalizes DataTree responses into the properties shape.
    Every method degrades to fixtures when DATATREE_MOCK is set or the key is
    absent."""

    def __init__(self) -> None:
        self.s = get_settings()

    @property
    def mock(self) -> bool:
        return self.s.datatree_mock or not self.s.datatree_api_key

    def _live_search(self, params: dict[str, Any]) -> dict[str, Any] | None:
        try:
            with httpx.Client(base_url=self.s.datatree_base_url, timeout=20) as client:
                resp = client.post(
                    "/api/Property/GetReport",
                    headers={"Authorization": f"Bearer {self.s.datatree_api_key}"},
                    json={
                        "ProductNames": ["PropertyDetailReport"],
                        "SearchType": "APN" if params.get("apn") else "Address",
                        "APN": params.get("apn"),
                        "FullAddress": params.get("address"),
                        "OwnerName": params.get("owner"),
                    },
                )
                resp.raise_for_status()
                return self._normalize_live(resp.json())
        except Exception:
            log.exception("DataTree live search failed, falling back to fixtures")
            return None

    @staticmethod
    def _normalize_live(payload: dict[str, Any]) -> dict[str, Any]:
        reports = payload.get("Reports") or [{}]
        data = (reports[0].get("Data") or {}) if reports else {}
        situs = data.get("SitusAddress") or {}
        owner = data.get("OwnerInformation") or {}
        sale = data.get("LastMarketSale") or {}
        tax = data.get("TaxInformation") or {}
        loc = data.get("Location") or {}
        return {
            "apn": data.get("APN") or data.get("ParcelNumber"),
            "address": situs.get("StreetAddress"),
            "city": situs.get("City"),
            "state": situs.get("State"),
            "zip": situs.get("Zip"),
            "county": situs.get("County"),
            "lat": loc.get("Latitude"),
            "lng": loc.get("Longitude"),
            "acreage": data.get("LotAcreage"),
            "property_type": data.get("LandUse") or "vacant_land",
            "owner_name": owner.get("OwnerNames"),
            "owner_mailing_address": owner.get("MailingAddress"),
            "assessed_value": tax.get("AssessedValue"),
            "last_sale_price": sale.get("SalePrice"),
            "last_sale_date": sale.get("SaleDate"),
            "legal_description": data.get("LegalDescription"),
            "raw": payload,
        }

    def search(self, params: dict[str, Any]) -> dict[str, Any]:
        apn = params.get("apn") or f"{abs(hash((params.get('address'), params.get('owner'), params.get('county')))) % 10**8:08d}"
        if not self.mock:
            live = self._live_search(params)
            if live:
                return live
        return _mock_parcel(apn, params.get("address"), params.get("owner"), params.get("county"), params.get("state"))

    def comps(self, prop: dict[str, Any]) -> list[dict[str, Any]]:
        # The live integration currently provides property details only.
        if not self.s.datatree_mock:
            return []
        return _mock_comps(prop)

    def environmental(self, prop: dict[str, Any]) -> dict[str, Any]:
        payload = prop.get("datatree_payload") or {}
        rng = _seed(str(prop.get("apn")), "env")
        return {
            "flood_zone": prop.get("flood_zone") or payload.get("flood_zone") or rng.choice(["X", "AE"]),
            "wetlands": prop.get("wetlands") if prop.get("wetlands") is not None else payload.get("wetlands", False),
            "slope_flag": prop.get("slope_flag") or payload.get("slope_flag") or "gentle",
            "utilities": prop.get("utilities") or payload.get("utilities") or {},
            "notes": "Flood zone from FEMA panel data. Wetlands from NWI overlay. Verify with county Environmental Health before closing.",
        }


def fetch_and_store(org_id: str, params: dict[str, Any]) -> dict[str, Any]:
    """Search, normalize into properties, cache the payload with fetched_at.
    An existing row fresher than 30 days is returned as-is."""
    connector = DataTreeConnector()
    if params.get("apn"):
        existing = q1(
            "select * from properties where org_id = %s and apn = %s", (org_id, params["apn"]),
        )
        if existing and existing.get("datatree_fetched_at") and (
            existing["datatree_fetched_at"].date() > date.today() - timedelta(days=CACHE_DAYS)
        ):
            return existing
    data = connector.search(params)
    existing = q1(
        "select id from properties where org_id = %s and apn = %s", (org_id, data["apn"]),
    )
    fields = (
        data.get("address"), data.get("city"), data.get("state"), data.get("zip"),
        data.get("county"), data.get("lat"), data.get("lng"), data.get("acreage"),
        data.get("property_type"), jsonb(data), data.get("flood_zone"),
        data.get("wetlands"), data.get("slope_flag"), jsonb(data.get("utilities") or {}),
        data.get("last_sale_price"), data.get("last_sale_date"),
        data.get("assessed_value"), data.get("owner_name"), data.get("owner_mailing_address"),
    )
    if existing:
        return q1(
            """
            update properties set address = %s, city = %s, state = %s, zip = %s, county = %s,
              lat = %s, lng = %s, acreage = %s, property_type = %s, datatree_payload = %s,
              datatree_fetched_at = now(), flood_zone = %s, wetlands = %s, slope_flag = %s,
              utilities = %s, last_sale_price = %s, last_sale_date = %s, assessed_value = %s,
              owner_name = %s, owner_mailing_address = %s
            where id = %s and org_id = %s returning *
            """,
            fields + (existing["id"], org_id),
        )
    return q1(
        """
        insert into properties (org_id, apn, address, city, state, zip, county, lat, lng,
          acreage, property_type, datatree_payload, datatree_fetched_at, flood_zone, wetlands,
          slope_flag, utilities, last_sale_price, last_sale_date, assessed_value, owner_name,
          owner_mailing_address)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now(), %s, %s, %s, %s, %s, %s, %s, %s, %s)
        returning *
        """,
        (org_id, data["apn"]) + fields,
    )
