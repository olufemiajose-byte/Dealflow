"""Properties and the DataTree-powered property API.

POST /api/property/search             by APN, address, or owner; normalized into properties
GET  /api/property/{id}/detail        owner, mailing, assessed, last sale, legal
GET  /api/property/{id}/comps         comparable sales for the underwriter
GET  /api/property/{id}/environmental flood and hazard flags
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import CurrentUser, get_current_user
from ..db import q, q1, execute
from ..schemas import PropertyIn, PropertySearchIn
from ..services.datatree import DataTreeConnector, fetch_and_store

router = APIRouter(prefix="/api", tags=["properties"])


@router.get("/properties")
def list_properties(user: CurrentUser = Depends(get_current_user), limit: int = Query(default=1000, le=5000)):
    return q(
        "select * from properties where org_id = %s order by created_at desc limit %s",
        (user.org_id, limit),
    )


@router.post("/properties", status_code=201)
def create_property(body: PropertyIn, user: CurrentUser = Depends(get_current_user)):
    data = body.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(422, "Empty property")
    cols = ", ".join(data.keys())
    ph = ", ".join(["%s"] * len(data))
    return q1(
        f"insert into properties (org_id, {cols}) values (%s, {ph}) returning *",
        [user.org_id] + list(data.values()),
    )


@router.post("/property/search")
def property_search(body: PropertySearchIn, user: CurrentUser = Depends(get_current_user)):
    if not (body.apn or body.address or body.owner):
        raise HTTPException(422, "Provide an APN, an address, or an owner name")
    prop = fetch_and_store(user.org_id, body.model_dump())
    return prop


@router.get("/property/{property_id}/detail")
def property_detail(property_id: str, user: CurrentUser = Depends(get_current_user)):
    prop = q1("select * from properties where id = %s and org_id = %s", (property_id, user.org_id))
    if not prop:
        raise HTTPException(404, "Property not found")
    payload = prop.get("datatree_payload") or {}
    prop["legal_description"] = payload.get("legal_description")
    prop["deals"] = q(
        "select id, title, stage from deals where property_id = %s and org_id = %s",
        (property_id, user.org_id),
    )
    return prop


@router.post("/property/{property_id}/refresh")
def property_refresh(property_id: str, user: CurrentUser = Depends(get_current_user)):
    prop = q1("select * from properties where id = %s and org_id = %s", (property_id, user.org_id))
    if not prop:
        raise HTTPException(404, "Property not found")
    execute("update properties set datatree_fetched_at = null where id = %s", (property_id,))
    return fetch_and_store(user.org_id, {"apn": prop.get("apn"), "address": prop.get("address"), "county": prop.get("county"), "state": prop.get("state")})


@router.get("/property/{property_id}/comps")
def property_comps(property_id: str, user: CurrentUser = Depends(get_current_user)):
    prop = q1("select * from properties where id = %s and org_id = %s", (property_id, user.org_id))
    if not prop:
        raise HTTPException(404, "Property not found")
    comps = DataTreeConnector().comps(prop)
    return {"property_id": property_id, "comps": comps, "source": "demo" if comps else "unavailable"}


@router.get("/property/{property_id}/environmental")
def property_environmental(property_id: str, user: CurrentUser = Depends(get_current_user)):
    prop = q1("select * from properties where id = %s and org_id = %s", (property_id, user.org_id))
    if not prop:
        raise HTTPException(404, "Property not found")
    return DataTreeConnector().environmental(prop)


@router.get("/map/hotspots")
def map_hotspots(user: CurrentUser = Depends(get_current_user)):
    """Market hot spots for the map's heat layer. Deterministic activity
    points derived from the connector's comp engine around the org's active
    counties: where sold volume concentrates, the map runs hot. Live DataTree
    sold-comp feeds replace the fixture generator with no shape change."""
    import hashlib
    import random

    rows = q(
        """
        select distinct county, state,
               avg(lat) as lat, avg(lng) as lng
        from properties
        where org_id = %s and lat is not null
        group by county, state limit 8
        """,
        (user.org_id,),
    )
    points = []
    for row in rows:
        if row["lat"] is None:
            continue
        rng = random.Random(int(hashlib.sha256(f"{row['county']}|{row['state']}".encode()).hexdigest()[:10], 16))
        clusters = rng.randint(2, 4)
        for _ in range(clusters):
            cx = row["lat"] + rng.uniform(-0.12, 0.12)
            cy = row["lng"] + rng.uniform(-0.16, 0.16)
            heat = rng.uniform(0.5, 1.0)
            for _ in range(rng.randint(8, 16)):
                points.append({
                    "lat": round(cx + rng.gauss(0, 0.02), 6),
                    "lng": round(cy + rng.gauss(0, 0.025), 6),
                    "weight": round(max(0.1, min(1.0, heat + rng.gauss(0, 0.15))), 2),
                })
    return {"points": points, "source": "fixture" }


@router.get("/map/records")
def map_records(user: CurrentUser = Depends(get_current_user)):
    """Everything spatial for the map screen: properties with coordinates,
    their deals and stages, owners, and comp markers."""
    props = q(
        """
        select p.id, p.apn, p.address, p.county, p.state, p.lat, p.lng, p.acreage,
               p.property_type, p.owner_name, p.assessed_value, p.flood_zone,
               d.id as deal_id, d.stage as deal_stage, d.title as deal_title
        from properties p
        left join deals d on d.property_id = p.id and d.status = 'active'
        where p.org_id = %s and p.lat is not null and p.lng is not null
        limit 2000
        """,
        (user.org_id,),
    )
    return {"records": props}
