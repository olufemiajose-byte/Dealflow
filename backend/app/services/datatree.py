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

ENV_VERIFICATION_NEXT_STEP = (
    "Verify FEMA flood panel, USFWS NWI wetlands overlay, USGS/county topography and slope, "
    "and utility availability with county Environmental Health before closing."
)


class PropertyDataUnavailableError(RuntimeError):
    """Raised in live mode when verified vendor property detail data is unavailable."""

    def __init__(self, message: str, next_step: str) -> None:
        super().__init__(message)
        self.message = message
        self.next_step = next_step


def _has_verified_identity(prop: dict[str, Any], payload: dict[str, Any]) -> bool:
    return any(
        prop.get(k) or payload.get(k)
        for k in ("apn", "address", "owner_name", "legal_description")
    )


def property_source(prop: dict[str, Any]) -> dict[str, Any]:
    """Classify provenance of a stored property record."""
    payload = prop.get("datatree_payload") or {}
    if isinstance(payload, dict) and (
        payload.get("source") == "live"
        or (payload.get("raw") is not None and payload.get("source") != "demo")
    ):
        if _has_verified_identity(prop, payload):
            return {
                "data_source": "live",
                "data_source_note": "Verified live DataTree property detail report.",
                "data_next_step": None,
            }
        return {
            "data_source": "unverified",
            "data_source_note": "Incomplete DataTree payload without verified parcel identifiers or ownership details.",
            "data_next_step": (
                "Refresh with a live DataTree lookup or verify parcel ownership, tax assessment, "
                "and legal description against county assessor and title records."
            ),
        }
    if isinstance(payload, dict) and payload:
        return {
            "data_source": "demo",
            "data_source_note": "Demo data. Ownership, valuation, and legal details are simulated.",
            "data_next_step": (
                "Enable live DataTree (DATATREE_MOCK=false with DATATREE_API_KEY) or verify "
                "parcel ownership, tax assessment, and legal description against county assessor and title records."
            ),
        }
    return {
        "data_source": "unverified",
        "data_source_note": "Manual or imported record without verified DataTree property detail.",
        "data_next_step": (
            "Run a live DataTree lookup or verify parcel ownership, tax assessment, "
            "and legal description against county assessor and title records."
        ),
    }


def enrich_property(prop: dict[str, Any], connector: "DataTreeConnector | None" = None) -> dict[str, Any]:
    """Attach explicit property-detail and environmental provenance to a property dict."""
    enriched = dict(prop)
    payload = enriched.get("datatree_payload") or {}
    if isinstance(payload, dict) and not enriched.get("legal_description"):
        enriched["legal_description"] = payload.get("legal_description")
    enriched.update(property_source(enriched))
    env = (connector or DataTreeConnector()).environmental(enriched)
    enriched["environmental_source"] = env["source"]
    enriched["environmental_notes"] = env["notes"]
    enriched["environmental_next_step"] = env.get("next_step")
    return enriched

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
        "source": "demo",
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
    Fixtures are returned only when DATATREE_MOCK is explicitly enabled."""

    def __init__(self) -> None:
        self.s = get_settings()

    @property
    def mock(self) -> bool:
        return bool(self.s.datatree_mock)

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
            log.exception("DataTree live search failed")
            return None

    @staticmethod
    def _normalize_live(payload: dict[str, Any]) -> dict[str, Any] | None:
        reports = payload.get("Reports") or []
        data = (reports[0].get("Data") or {}) if reports and isinstance(reports[0], dict) else {}
        situs = data.get("SitusAddress") or {}
        owner = data.get("OwnerInformation") or {}
        sale = data.get("LastMarketSale") or {}
        tax = data.get("TaxInformation") or {}
        loc = data.get("Location") or {}
        apn = data.get("APN") or data.get("ParcelNumber")
        address = situs.get("StreetAddress")
        owner_name = owner.get("OwnerNames")
        legal = data.get("LegalDescription")
        if not any([apn, address, owner_name, legal]):
            return None
        return {
            "apn": apn,
            "address": address,
            "city": situs.get("City"),
            "state": situs.get("State"),
            "zip": situs.get("Zip"),
            "county": situs.get("County"),
            "lat": loc.get("Latitude"),
            "lng": loc.get("Longitude"),
            "acreage": data.get("LotAcreage"),
            "property_type": data.get("LandUse"),
            "owner_name": owner_name,
            "owner_mailing_address": owner.get("MailingAddress"),
            "assessed_value": tax.get("AssessedValue"),
            "last_sale_price": sale.get("SalePrice"),
            "last_sale_date": sale.get("SaleDate"),
            "legal_description": legal,
            "source": "live",
            "raw": payload,
        }

    def search(self, params: dict[str, Any]) -> dict[str, Any]:
        if self.mock:
            apn = params.get("apn") or f"{abs(hash((params.get('address'), params.get('owner'), params.get('county')))) % 10**8:08d}"
            return _mock_parcel(apn, params.get("address"), params.get("owner"), params.get("county"), params.get("state"))
        if not self.s.datatree_api_key:
            raise PropertyDataUnavailableError(
                "Live property detail lookup is unavailable because DataTree is not configured.",
                "Set DATATREE_API_KEY for live DataTree lookups, or enter verified county assessor and title records manually.",
            )
        live = self._live_search(params)
        if not live:
            raise PropertyDataUnavailableError(
                "Live property detail is unavailable for this parcel from DataTree.",
                "Verify the APN or address and retry, or confirm ownership, tax assessment, and legal description from county assessor and title records.",
            )
        if not live.get("apn") and params.get("apn"):
            live["apn"] = params["apn"]
        return live

    def comps(self, prop: dict[str, Any]) -> list[dict[str, Any]]:
        # Live comps endpoint wiring follows the same slot; fixtures until then.
        return _mock_comps(prop)

    def environmental(self, prop: dict[str, Any]) -> dict[str, Any]:
        payload = prop.get("datatree_payload") or {}
        if not isinstance(payload, dict):
            payload = {}
        prop_source = property_source(prop)["data_source"]
        stored_flood = prop.get("flood_zone") if prop.get("flood_zone") is not None else payload.get("flood_zone")
        stored_wetlands = prop.get("wetlands") if prop.get("wetlands") is not None else payload.get("wetlands")
        stored_slope = prop.get("slope_flag") if prop.get("slope_flag") is not None else payload.get("slope_flag")
        stored_utilities = prop.get("utilities") or payload.get("utilities") or {}

        if self.mock:
            rng = _seed(str(prop.get("apn")), "env")
            return {
                "source": "demo",
                "flood_zone": stored_flood or rng.choice(["X", "AE"]),
                "wetlands": stored_wetlands if stored_wetlands is not None else False,
                "slope_flag": stored_slope or "gentle",
                "utilities": stored_utilities,
                "notes": "Demo data. Flood zone, wetlands, slope, and utility flags are simulated and not verified against FEMA, NWI, or county records.",
                "next_step": ENV_VERIFICATION_NEXT_STEP,
            }

        if prop_source == "demo":
            return {
                "source": "demo",
                "flood_zone": stored_flood,
                "wetlands": stored_wetlands,
                "slope_flag": stored_slope,
                "utilities": stored_utilities,
                "notes": "Demo data on file. Flood zone, wetlands, slope, and utility flags are simulated and not verified for live use.",
                "next_step": f"Refresh with a live DataTree lookup. {ENV_VERIFICATION_NEXT_STEP}",
            }

        if payload.get("environmental_source") == "live":
            return {
                "source": "live",
                "flood_zone": stored_flood,
                "wetlands": stored_wetlands,
                "slope_flag": stored_slope,
                "utilities": stored_utilities,
                "notes": "Verified environmental overlay data on file. Confirm with county Environmental Health before closing.",
                "next_step": None,
            }

        has_manual_fields = any(
            v is not None for v in (stored_flood, stored_wetlands, stored_slope)
        ) or bool(stored_utilities)
        if has_manual_fields:
            return {
                "source": "unverified",
                "flood_zone": stored_flood,
                "wetlands": stored_wetlands,
                "slope_flag": stored_slope,
                "utilities": stored_utilities,
                "notes": "Environmental fields on file are unverified manual entries. Live FEMA, NWI, slope, and utility feeds are not connected.",
                "next_step": ENV_VERIFICATION_NEXT_STEP,
            }

        return {
            "source": "unavailable",
            "flood_zone": None,
            "wetlands": None,
            "slope_flag": None,
            "utilities": {},
            "notes": "Live environmental data is unavailable. DataTree property detail reports do not include verified FEMA flood, NWI wetlands, slope, or utility overlays.",
            "next_step": ENV_VERIFICATION_NEXT_STEP,
        }


def fetch_and_store(
    org_id: str,
    params: dict[str, Any],
    force_refresh: bool = False,
    property_id: str | None = None,
) -> dict[str, Any]:
    """Search, normalize into properties, cache the payload with fetched_at.
    An existing row fresher than 30 days is returned as-is unless force_refresh
    is set or a demo row is encountered while running in live mode."""
    connector = DataTreeConnector()
    if not force_refresh and params.get("apn"):
        existing = q1(
            "select * from properties where org_id = %s and apn = %s", (org_id, params["apn"]),
        )
        if existing and existing.get("datatree_fetched_at") and (
            existing["datatree_fetched_at"].date() > date.today() - timedelta(days=CACHE_DAYS)
        ):
            if connector.mock or property_source(existing)["data_source"] == "live":
                return existing
    data = connector.search(params)
    existing = None
    if data.get("apn"):
        existing = q1(
            "select * from properties where org_id = %s and apn = %s", (org_id, data["apn"]),
        )
    if existing is None and property_id:
        existing = q1(
            "select * from properties where id = %s and org_id = %s", (property_id, org_id),
        )
    preserve_existing = (
        existing is not None
        and data.get("source") == "live"
        and property_source(existing)["data_source"] != "demo"
    )

    def _pick(key: str) -> Any:
        val = data.get(key)
        if val is not None:
            return val
        return existing.get(key) if preserve_existing else None

    owner_changed = (
        existing is not None
        and data.get("owner_name") is not None
        and existing.get("owner_name") is not None
        and data["owner_name"] != existing["owner_name"]
    )
    owner_mailing_address = (
        data.get("owner_mailing_address")
        if owner_changed
        else _pick("owner_mailing_address")
    )
    utilities = data.get("utilities") or (existing.get("utilities") if preserve_existing else None) or {}
    fields = (
        _pick("address"), _pick("city"), _pick("state"), _pick("zip"),
        _pick("county"), _pick("lat"), _pick("lng"), _pick("acreage"),
        _pick("property_type"), jsonb(data), _pick("flood_zone"),
        _pick("wetlands"), _pick("slope_flag"), jsonb(utilities),
        _pick("last_sale_price"), _pick("last_sale_date"),
        _pick("assessed_value"), _pick("owner_name"), owner_mailing_address,
    )
    if existing:
        return q1(
            """
            update properties set apn = coalesce(%s, apn),
              address = %s, city = %s, state = %s, zip = %s, county = %s,
              lat = %s, lng = %s, acreage = %s, property_type = %s, datatree_payload = %s,
              datatree_fetched_at = now(), flood_zone = %s, wetlands = %s, slope_flag = %s,
              utilities = %s, last_sale_price = %s, last_sale_date = %s, assessed_value = %s,
              owner_name = %s, owner_mailing_address = %s
            where id = %s and org_id = %s returning *
            """,
            (data.get("apn"),) + fields + (existing["id"], org_id),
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
        (org_id, data.get("apn")) + fields,
    )
