"""Focused tests for the brokerage listing conversion vertical skill.

Covers:
- The 250 views / 22 saves validation scenario (without benchmark, with firm
  comparable history, and with a verified phone routing failure).
- Guardrails: never inventing expected-call benchmarks; never claiming cause
  from conversion rates alone.
- Funnel stage classification (inquiry conversion, interest, on-track,
  benchmark required, attribution mismatch, insufficient data).
- Provider-neutral input validation (time bounds, calls/messages resolution).
- Authenticated, tenant-safe API behavior and cross-tenant deal isolation.
- In-process parent COO chat dispatch interface.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.auth import CurrentUser, get_current_user
from app.main import app as main_app
from app.routes.listing_conversion import router as listing_conversion_router
from app.services import listing_conversion as svc
from app.services.listing_conversion import (
    COO_TOOL_SPEC,
    ListingConversionRequest,
    diagnose_listing_conversion,
    run_listing_conversion_skill,
)


def _base_250_22_payload(**overrides) -> dict:
    payload = {
        "listing_id": "mls-1042-oak",
        "label": "1042 Oak St",
        "source_system": "portal_analytics_export",
        "window_start": "2026-11-01",
        "window_end": "2026-11-14",
        "attribution_notes": "Unique tracking number plus portal inquiry webhook",
        "metrics": {
            "views": 250,
            "saves": 22,
            "inquiries": 0,
        },
    }
    payload.update(overrides)
    return payload


def test_250_views_22_saves_without_benchmark_never_invents_expected_calls():
    result = run_listing_conversion_skill("org-a", _base_250_22_payload())

    assert result["funnel_stage"] == "inquiry_conversion_stage"
    assert result["channel_defect_detected"] is False
    assert result["observed_metrics"]["views"] == 250
    assert result["observed_metrics"]["saves"] == 22
    assert result["observed_metrics"]["inquiries"] == 0
    assert result["observed_metrics"]["window_days"] == 14
    assert result["observed_metrics"]["save_rate"] == 0.088
    assert result["observed_metrics"]["inquiry_per_view_rate"] == 0.0
    assert result["observed_metrics"]["inquiry_per_save_rate"] == 0.0

    # No comparable history or target supplied: never invent an expected-call benchmark.
    assert result["benchmark"]["source"] == "none"
    assert result["benchmark"]["comparable_history"] is None
    assert result["benchmark"]["configured_target"] is None
    assert any("cannot be established" in item for item in result["not_proven"])
    assert any("rates alone do not prove" in item.lower() for item in result["not_proven"])

    # Concrete checks proposed, not claimed as proven causes.
    kinds = [r["kind"] for r in result["recommended_checks_and_fixes"]]
    assert "check" in kinds
    assert "data_gap" in kinds
    assert "fix" not in kinds
    assert result["proposed_actions"][0]["type"] == "create_task"


def test_250_views_22_saves_with_comparable_firm_history():
    payload = _base_250_22_payload(
        comparable_history=[
            {"listing_id": "comp-1", "views": 260, "saves": 21, "inquiries": 4, "window_days": 14},
            {"listing_id": "comp-2", "views": 240, "saves": 19, "inquiries": 4, "window_days": 14},
            {"listing_id": "comp-3", "views": 250, "saves": 20, "inquiries": 4, "window_days": 14},
        ]
    )
    result = run_listing_conversion_skill("org-a", payload)

    assert result["funnel_stage"] == "inquiry_conversion_stage"
    assert result["benchmark"]["source"] == "comparable_firm_history"
    hist = result["benchmark"]["comparable_history"]
    assert hist["comparable_count"] == 3
    assert hist["save_rate"] == 0.08
    assert hist["inquiry_per_view_rate"] == 0.016
    assert hist["inquiry_per_save_rate"] == 0.2
    assert hist["implied_expected_inquiries_from_views"] == 4.0
    assert hist["implied_expected_inquiries_from_saves"] == 4.4

    # Even with firm history, rates alone do not prove root cause.
    assert result["channel_defect_detected"] is False
    assert any("rates alone do not prove" in item.lower() for item in result["not_proven"])


def test_250_views_22_saves_with_verified_phone_routing_defect():
    payload = _base_250_22_payload(
        metrics={"views": 250, "saves": 22, "calls": 0, "messages": 0},
        channel_checks={"phone_number_verified": False},
    )
    result = run_listing_conversion_skill("org-a", payload)

    assert result["observed_metrics"]["inquiries"] == 0
    assert result["funnel_stage"] == "inquiry_conversion_stage"
    assert result["channel_defect_detected"] is True
    assert any("phone number failed routing verification" in f for f in result["proven_facts"])
    top_rec = result["recommended_checks_and_fixes"][0]
    assert top_rec["kind"] == "fix"
    assert top_rec["priority"] == "high"


def test_interest_stage_with_configured_target():
    payload = _base_250_22_payload(
        metrics={"views": 300, "saves": 6, "inquiries": 1},
        target={"target_label": "Single-family 400k-600k", "min_save_rate": 0.06},
    )
    result = run_listing_conversion_skill("org-a", payload)

    assert result["funnel_stage"] == "interest_stage"
    assert result["benchmark"]["source"] == "configured_target"
    assert result["observed_metrics"]["save_rate"] == 0.02


def test_on_track_when_meeting_firm_baseline():
    payload = _base_250_22_payload(
        metrics={"views": 250, "saves": 22, "inquiries": 5},
        comparable_history=[
            {"listing_id": "comp-1", "views": 250, "saves": 20, "inquiries": 4, "window_days": 14},
        ],
    )
    result = run_listing_conversion_skill("org-a", payload)

    assert result["funnel_stage"] == "on_track"
    assert result["proposed_actions"] == []


def test_benchmark_required_when_nonzero_inquiries_without_baseline():
    payload = _base_250_22_payload(metrics={"views": 250, "saves": 22, "inquiries": 3})
    result = run_listing_conversion_skill("org-a", payload)

    assert result["funnel_stage"] == "benchmark_required"
    assert result["benchmark"]["source"] == "none"


def test_unmeasurable_save_target_with_zero_saves_never_reports_on_track():
    payload = _base_250_22_payload(
        metrics={"views": 250, "saves": 0, "inquiries": 0},
        target={"min_inquiry_per_save_rate": 0.2},
    )
    result = run_listing_conversion_skill("org-a", payload)

    assert result["funnel_stage"] == "benchmark_required"
    assert any("could not be evaluated" in item for item in result["not_proven"])


def test_attribution_mismatch_and_insufficient_data():
    mismatch = run_listing_conversion_skill(
        "org-a",
        _base_250_22_payload(metrics={"views": 10, "saves": 22, "inquiries": 0}),
    )
    assert mismatch["funnel_stage"] == "attribution_mismatch"

    zero_views = run_listing_conversion_skill(
        "org-a",
        _base_250_22_payload(metrics={"views": 0, "saves": 0, "inquiries": 0}),
    )
    assert zero_views["funnel_stage"] == "insufficient_data"

    zero_views_with_defect = run_listing_conversion_skill(
        "org-a",
        _base_250_22_payload(
            metrics={"views": 0, "saves": 0, "inquiries": 0},
            channel_checks={"phone_number_verified": False},
        ),
    )
    assert zero_views_with_defect["funnel_stage"] == "insufficient_data"
    assert zero_views_with_defect["channel_defect_detected"] is True
    assert zero_views_with_defect["recommended_checks_and_fixes"][0]["kind"] == "fix"


def test_mismatched_comparables_excluded_from_history_baseline():
    payload = _base_250_22_payload(
        comparable_history=[
            {"listing_id": "bad-comp", "views": 10, "saves": 50, "inquiries": 20, "window_days": 14},
            {"listing_id": "good-comp", "views": 250, "saves": 20, "inquiries": 4, "window_days": 14},
        ]
    )
    result = run_listing_conversion_skill("org-a", payload)

    hist = result["benchmark"]["comparable_history"]
    assert hist["comparable_count"] == 1
    assert hist["save_rate"] == 0.08
    assert hist["inquiry_per_view_rate"] == 0.016


def test_validation_rejects_inverted_window_and_bad_inquiry_breakdown():
    with pytest.raises(ValidationError):
        ListingConversionRequest.model_validate(
            _base_250_22_payload(window_start="2026-11-15", window_end="2026-11-14")
        )

    with pytest.raises(ValidationError):
        ListingConversionRequest.model_validate(
            _base_250_22_payload(metrics={"views": 100, "saves": 10, "inquiries": 1, "calls": 2})
        )

    with pytest.raises(ValidationError):
        ListingConversionRequest.model_validate(_base_250_22_payload(deal_id="not-a-uuid"))


def test_coo_tool_spec_is_valid_for_parent_dispatch():
    assert COO_TOOL_SPEC["name"] == "diagnose_listing_conversion"
    assert "input_schema" in COO_TOOL_SPEC
    assert "properties" in COO_TOOL_SPEC["input_schema"]
    assert "metrics" in COO_TOOL_SPEC["input_schema"]["properties"]


def test_api_requires_authentication():
    app = FastAPI()
    app.include_router(listing_conversion_router)
    client = TestClient(app)

    resp = client.post("/api/brokerage/listing-conversion/diagnose", json=_base_250_22_payload())
    assert resp.status_code == 401

    schema_resp = client.get("/api/brokerage/listing-conversion/schema")
    assert schema_resp.status_code == 401


def test_routes_mounted_on_main_app():
    paths = main_app.openapi()["paths"]
    assert "/api/brokerage/listing-conversion/diagnose" in paths
    assert "/api/brokerage/listing-conversion/schema" in paths


def test_api_enforces_tenant_isolation_on_deal_id(monkeypatch):
    deal_a_id = "11111111-1111-1111-1111-111111111111"
    fake_deals = {
        (deal_a_id, "org-a"): {"id": deal_a_id, "title": "1042 Oak St", "stage": "disposition", "value": 485000},
    }

    def fake_verify(deal_id: str, org_id: str):
        return fake_deals.get((deal_id, org_id))

    monkeypatch.setattr(svc, "_verify_deal_in_org", fake_verify)

    app = FastAPI()
    app.include_router(listing_conversion_router)

    user_a = CurrentUser(id="u-a", org_id="org-a", email="a@firm.test", full_name="Alice", role_key="broker_agent")
    user_b = CurrentUser(id="u-b", org_id="org-b", email="b@other.test", full_name="Bob", role_key="broker_agent")

    # Org A accesses its own deal.
    app.dependency_overrides[get_current_user] = lambda: user_a
    client = TestClient(app)
    ok_resp = client.post(
        "/api/brokerage/listing-conversion/diagnose",
        json=_base_250_22_payload(deal_id=deal_a_id),
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["org_id"] == "org-a"
    assert body["deal_id"] == deal_a_id
    assert body["proposed_actions"][0]["payload"]["deal_id"] == deal_a_id

    # Malformed deal_id returns 422 instead of hitting DB UUID cast (500).
    bad_id_resp = client.post(
        "/api/brokerage/listing-conversion/diagnose",
        json=_base_250_22_payload(deal_id="not-a-uuid"),
    )
    assert bad_id_resp.status_code == 422

    # Org B cannot reference Org A's deal_id and cannot spoof org_id in request body.
    app.dependency_overrides[get_current_user] = lambda: user_b
    denied_resp = client.post(
        "/api/brokerage/listing-conversion/diagnose",
        json=_base_250_22_payload(deal_id=deal_a_id, org_id="org-a"),
    )
    assert denied_resp.status_code == 404

    # Without deal_id, Org B gets its own org_id even if body tries to spoof org_id.
    own_resp = client.post(
        "/api/brokerage/listing-conversion/diagnose",
        json=_base_250_22_payload(org_id="org-a"),
    )
    assert own_resp.status_code == 200
    assert own_resp.json()["org_id"] == "org-b"

    # Authenticated schema endpoint succeeds and binds caller org_id.
    schema_resp = client.get("/api/brokerage/listing-conversion/schema")
    assert schema_resp.status_code == 200
    assert schema_resp.json()["org_id"] == "org-b"
    assert schema_resp.json()["tool_spec"]["name"] == "diagnose_listing_conversion"
