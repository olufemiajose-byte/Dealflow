"""Brokerage listing conversion API.

Provider-neutral, tenant-safe endpoints for diagnosing listing funnel
conversion from attributable, time-bounded views, saves, and inquiries.
Read-only: never sends external messages or executes writes.
"""
from fastapi import APIRouter, Depends, HTTPException

from ..auth import CurrentUser, get_current_user
from ..services.listing_conversion import (
    COO_TOOL_SPEC,
    ListingConversionRequest,
    diagnose_listing_conversion,
)

router = APIRouter(prefix="/api/brokerage/listing-conversion", tags=["brokerage"])


@router.post("/diagnose")
def diagnose(
    body: ListingConversionRequest,
    user: CurrentUser = Depends(get_current_user),
):
    try:
        return diagnose_listing_conversion(user.org_id, body)
    except LookupError as exc:
        raise HTTPException(404, str(exc))


@router.get("/schema")
def schema(user: CurrentUser = Depends(get_current_user)):
    """Provider-neutral request schema and COO tool spec for callers."""
    return {
        "org_id": user.org_id,
        "tool_spec": COO_TOOL_SPEC,
        "provider_integration_point": (
            "Map any MLS, portal analytics export, CRM, or call-tracking feed into "
            "ListingConversionRequest and POST to /api/brokerage/listing-conversion/diagnose."
        ),
    }
