"""Brokerage listing conversion diagnosis skill.

Provider-neutral workflow for diagnosing listing funnel performance from
attributable, time-bounded views, saves, and inquiries, optionally compared
against the firm's own comparable listing history or a configured target.

Guardrails:
- Never invents an expected-call or expected-inquiry benchmark when neither
  comparable firm history nor a configured target is supplied.
- Never claims a root cause (such as a broken phone number or pricing error)
  from conversion rates alone; separates proven facts from hypotheses to check.
- Never executes external messages or production writes; only returns
  DealFlow-compatible proposed_actions for confirmation.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Callable, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from ..db import q1

FunnelStage = Literal[
    "attribution_mismatch",
    "insufficient_data",
    "exposure_stage",
    "interest_stage",
    "inquiry_conversion_stage",
    "on_track",
    "benchmark_required",
]

BenchmarkSource = Literal[
    "none",
    "comparable_firm_history",
    "configured_target",
    "comparable_firm_history_and_configured_target",
]

BELOW_HISTORY_RATIO = 0.70


class ListingMetrics(BaseModel):
    views: int = Field(ge=0)
    saves: int = Field(ge=0)
    inquiries: Optional[int] = Field(default=None, ge=0)
    calls: Optional[int] = Field(default=None, ge=0)
    messages: Optional[int] = Field(default=None, ge=0)
    showings: Optional[int] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _resolve_inquiries(self) -> "ListingMetrics":
        if self.inquiries is None:
            if self.calls is None and self.messages is None:
                raise ValueError("Provide inquiries, or provide calls and/or messages")
            self.inquiries = (self.calls or 0) + (self.messages or 0)
        else:
            breakdown = (self.calls or 0) + (self.messages or 0)
            if breakdown > self.inquiries:
                raise ValueError("calls plus messages cannot exceed total inquiries")
        return self


class ListingChannelChecks(BaseModel):
    """Optional directly verified telemetry from customer systems.

    Only explicit False values here prove a channel defect; omitted fields are
    treated as unverified and remain checks rather than proven causes.
    """

    phone_number_verified: Optional[bool] = None
    tracking_number_active: Optional[bool] = None
    inquiry_form_verified: Optional[bool] = None
    days_on_market: Optional[int] = Field(default=None, ge=0)
    list_price: Optional[float] = Field(default=None, gt=0)
    recent_price_change: Optional[bool] = None


class ComparableListingPeriod(BaseModel):
    listing_id: str = Field(min_length=1, max_length=120)
    views: int = Field(ge=0)
    saves: int = Field(ge=0)
    inquiries: int = Field(ge=0)
    window_days: Optional[int] = Field(default=None, ge=1)
    segment: Optional[str] = Field(default=None, max_length=120)


class ConversionTarget(BaseModel):
    target_label: Optional[str] = Field(default=None, max_length=120)
    min_save_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    min_inquiry_per_view_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    min_inquiry_per_save_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    min_views_per_day: Optional[float] = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def _require_at_least_one_threshold(self) -> "ConversionTarget":
        if (
            self.min_save_rate is None
            and self.min_inquiry_per_view_rate is None
            and self.min_inquiry_per_save_rate is None
            and self.min_views_per_day is None
        ):
            raise ValueError("Configured target must include at least one threshold")
        return self


class ListingConversionRequest(BaseModel):
    listing_id: str = Field(min_length=1, max_length=120)
    deal_id: Optional[str] = Field(default=None, max_length=64)
    label: Optional[str] = Field(default=None, max_length=240)
    source_system: str = Field(min_length=1, max_length=120)
    window_start: date
    window_end: date
    attribution_notes: Optional[str] = Field(default=None, max_length=500)
    metrics: ListingMetrics
    channel_checks: Optional[ListingChannelChecks] = None
    comparable_history: list[ComparableListingPeriod] = Field(default_factory=list, max_length=200)
    target: Optional[ConversionTarget] = None

    @model_validator(mode="after")
    def _validate_window(self) -> "ListingConversionRequest":
        if self.window_end < self.window_start:
            raise ValueError("window_end must be on or after window_start")
        return self


# Tool specification matching backend/app/services/coo.py COO_TOOLS format so
# parent COO chat dispatch can register this skill without guessing its schema.
COO_TOOL_SPEC: dict[str, Any] = {
    "name": "diagnose_listing_conversion",
    "description": (
        "Diagnose brokerage listing funnel conversion from attributable, time-bounded "
        "views, saves, and inquiries, plus optional firm comparable history or a "
        "configured target. Never invents benchmarks or claims cause from rates alone."
    ),
    "input_schema": ListingConversionRequest.model_json_schema(),
}


def _safe_rate(num: int, den: int) -> Optional[float]:
    if den <= 0:
        return None
    return round(num / den, 4)


def _fmt_pct(rate: Optional[float]) -> str:
    if rate is None:
        return "n/a"
    return f"{rate * 100:.1f}%"


def _verify_deal_in_org(deal_id: str, org_id: str) -> Optional[dict[str, Any]]:
    return q1(
        "select id, title, stage, value from deals where id = %s and org_id = %s",
        (deal_id, org_id),
    )


def _compute_history_baseline(
    comparables: list[ComparableListingPeriod],
    views: int,
    saves: int,
) -> Optional[dict[str, Any]]:
    valid = [
        c for c in comparables
        if c.views > 0 and c.saves <= c.views and c.inquiries <= c.views
    ]
    if not valid:
        return None
    total_views = sum(c.views for c in valid)
    total_saves = sum(c.saves for c in valid)
    total_inquiries = sum(c.inquiries for c in valid)

    save_rate = _safe_rate(total_saves, total_views)
    inquiry_per_view = _safe_rate(total_inquiries, total_views)
    inquiry_per_save = _safe_rate(total_inquiries, total_saves)

    timed = [c for c in valid if c.window_days and c.window_days > 0]
    views_per_day = (
        round(sum(c.views for c in timed) / sum(c.window_days for c in timed), 2)
        if timed
        else None
    )

    implied_from_views = (
        round(views * inquiry_per_view, 2) if inquiry_per_view is not None and views > 0 else None
    )
    implied_from_saves = (
        round(saves * inquiry_per_save, 2) if inquiry_per_save is not None and saves > 0 else None
    )

    return {
        "comparable_count": len(valid),
        "total_views": total_views,
        "total_saves": total_saves,
        "total_inquiries": total_inquiries,
        "save_rate": save_rate,
        "inquiry_per_view_rate": inquiry_per_view,
        "inquiry_per_save_rate": inquiry_per_save,
        "views_per_day": views_per_day,
        "implied_expected_inquiries_from_views": implied_from_views,
        "implied_expected_inquiries_from_saves": implied_from_saves,
    }


def _compute_target_baseline(
    target: Optional[ConversionTarget],
    views: int,
    saves: int,
) -> Optional[dict[str, Any]]:
    if target is None:
        return None
    implied_from_views = (
        round(views * target.min_inquiry_per_view_rate, 2)
        if target.min_inquiry_per_view_rate is not None and views > 0
        else None
    )
    implied_from_saves = (
        round(saves * target.min_inquiry_per_save_rate, 2)
        if target.min_inquiry_per_save_rate is not None and saves > 0
        else None
    )
    return {
        "target_label": target.target_label,
        "min_save_rate": target.min_save_rate,
        "min_inquiry_per_view_rate": target.min_inquiry_per_view_rate,
        "min_inquiry_per_save_rate": target.min_inquiry_per_save_rate,
        "min_views_per_day": target.min_views_per_day,
        "implied_expected_inquiries_from_views": implied_from_views,
        "implied_expected_inquiries_from_saves": implied_from_saves,
    }


def _detect_channel_defects(checks: Optional[ListingChannelChecks]) -> list[dict[str, str]]:
    if checks is None:
        return []
    defects: list[dict[str, str]] = []
    if checks.phone_number_verified is False:
        defects.append({
            "field": "phone_number_verified",
            "fact": "Verified channel check shows the listing phone number failed routing verification.",
            "fix_title": "Repair listing phone number routing",
            "fix_detail": (
                "Update the published phone number or call-forwarding rule on the listing source, "
                "then place a live test call to confirm it rings the assigned agent or intake line."
            ),
        })
    if checks.tracking_number_active is False:
        defects.append({
            "field": "tracking_number_active",
            "fact": "Verified channel check shows the attributed call-tracking number is inactive.",
            "fix_title": "Reactivate or reassign listing call-tracking number",
            "fix_detail": (
                "Re-enable the tracking number in the telephony system or map an active number to "
                "this listing and verify call attribution logs."
            ),
        })
    if checks.inquiry_form_verified is False:
        defects.append({
            "field": "inquiry_form_verified",
            "fact": "Verified channel check shows the listing inquiry form failed delivery verification.",
            "fix_title": "Repair listing inquiry form webhook or CRM routing",
            "fix_detail": (
                "Fix the form destination or webhook mapping on the listing portal and submit a "
                "test inquiry to confirm it creates a lead record."
            ),
        })
    return defects


def diagnose_listing_conversion(
    org_id: str,
    request: ListingConversionRequest,
    *,
    verify_deal_fn: Optional[Callable[[str, str], Optional[dict[str, Any]]]] = None,
) -> dict[str, Any]:
    """Run the brokerage listing conversion diagnosis for a single tenant org.

    Raises LookupError if request.deal_id is supplied and does not belong to org_id.
    """
    deal_record: Optional[dict[str, Any]] = None
    if request.deal_id:
        lookup = verify_deal_fn or _verify_deal_in_org
        deal_record = lookup(request.deal_id, org_id)
        if not deal_record:
            raise LookupError("Deal not found")

    m = request.metrics
    inquiries = m.inquiries or 0
    window_days = (request.window_end - request.window_start).days + 1
    views_per_day = round(m.views / window_days, 2)
    save_rate = _safe_rate(m.saves, m.views)
    inquiry_per_view = _safe_rate(inquiries, m.views)
    inquiry_per_save = _safe_rate(inquiries, m.saves)

    observed_metrics = {
        "views": m.views,
        "saves": m.saves,
        "inquiries": inquiries,
        "calls": m.calls,
        "messages": m.messages,
        "showings": m.showings,
        "window_start": request.window_start.isoformat(),
        "window_end": request.window_end.isoformat(),
        "window_days": window_days,
        "views_per_day": views_per_day,
        "save_rate": save_rate,
        "inquiry_per_view_rate": inquiry_per_view,
        "inquiry_per_save_rate": inquiry_per_save,
    }

    history_baseline = _compute_history_baseline(request.comparable_history, m.views, m.saves)
    target_baseline = _compute_target_baseline(request.target, m.views, m.saves)

    if history_baseline and target_baseline:
        benchmark_source: BenchmarkSource = "comparable_firm_history_and_configured_target"
    elif history_baseline:
        benchmark_source = "comparable_firm_history"
    elif target_baseline:
        benchmark_source = "configured_target"
    else:
        benchmark_source = "none"

    benchmark = {
        "source": benchmark_source,
        "comparable_history": history_baseline,
        "configured_target": target_baseline,
    }

    channel_defects = _detect_channel_defects(request.channel_checks)
    listing_name = request.label or (deal_record.get("title") if deal_record else None) or request.listing_id

    proven_facts: list[str] = [
        (
            f"From {request.window_start.isoformat()} through {request.window_end.isoformat()} "
            f"({window_days} days), {listing_name} recorded {m.views} attributed views, "
            f"{m.saves} saves ({_fmt_pct(save_rate)} of views), and {inquiries} attributed "
            f"inquiries ({_fmt_pct(inquiry_per_view)} of views, {_fmt_pct(inquiry_per_save)} of saves) "
            f"from source {request.source_system}."
        )
    ]
    for defect in channel_defects:
        proven_facts.append(defect["fact"])

    not_proven: list[str] = []
    recommendations: list[dict[str, Any]] = []
    proposed_actions: list[dict[str, Any]] = []

    # 1. Check attribution anomalies before interpreting rates.
    if m.saves > m.views or inquiries > m.views:
        funnel_stage: FunnelStage = "attribution_mismatch"
        proven_facts.append(
            "Saves or inquiries exceed views in the reported window, which indicates an attribution "
            "or source-window mismatch rather than a reliable conversion rate."
        )
        not_proven.append(
            "True listing conversion rates cannot be determined until views, saves, and inquiries "
            "are aligned to the same listing, source, and date window."
        )
        recommendations.append({
            "priority": "high",
            "kind": "check",
            "title": "Reconcile listing attribution window and sources",
            "detail": (
                "Verify that views, saves, and inquiries come from matching date boundaries and "
                "listing IDs before making pricing or marketing changes."
            ),
        })
    elif m.views == 0:
        funnel_stage = "insufficient_data"
        proven_facts.append("Zero attributed views were recorded in the reporting window.")
        not_proven.append(
            "Conversion efficiency cannot be evaluated with zero views, and the cause of zero "
            "views (syndication lag, paused listing, or tracking gap) is not proven from counts alone."
        )
        recommendations.append({
            "priority": "high",
            "kind": "check",
            "title": "Verify listing syndication and view tracking",
            "detail": (
                "Confirm the listing is live on target portals and that analytics events are "
                f"flowing from {request.source_system}."
            ),
        })
    else:
        # Evaluate against supplied baselines (never invent a benchmark).
        save_below = False
        inquiry_below = False
        exposure_below = False
        compared_any = False

        if history_baseline:
            h_save = history_baseline["save_rate"]
            h_inq_view = history_baseline["inquiry_per_view_rate"]
            h_inq_save = history_baseline["inquiry_per_save_rate"]
            h_vpd = history_baseline["views_per_day"]
            exp_v = history_baseline["implied_expected_inquiries_from_views"]
            exp_s = history_baseline["implied_expected_inquiries_from_saves"]

            proven_facts.append(
                f"Across {history_baseline['comparable_count']} comparable firm listing(s), "
                f"pooled rates are {_fmt_pct(h_save)} saves/view, {_fmt_pct(h_inq_view)} "
                f"inquiries/view, and {_fmt_pct(h_inq_save)} inquiries/save "
                f"(implying {exp_v if exp_v is not None else 'n/a'} inquiries from {m.views} views "
                f"and {exp_s if exp_s is not None else 'n/a'} inquiries from {m.saves} saves)."
            )

            if h_save is not None and h_save > 0 and save_rate is not None:
                compared_any = True
                if save_rate < h_save * BELOW_HISTORY_RATIO:
                    save_below = True
            if h_inq_view is not None and h_inq_view > 0 and inquiry_per_view is not None:
                compared_any = True
                if inquiry_per_view < h_inq_view * BELOW_HISTORY_RATIO or (inquiries == 0 and (exp_v or 0) >= 1.0):
                    inquiry_below = True
            if h_inq_save is not None and h_inq_save > 0 and inquiry_per_save is not None:
                compared_any = True
                if inquiry_per_save < h_inq_save * BELOW_HISTORY_RATIO or (inquiries == 0 and (exp_s or 0) >= 1.0):
                    inquiry_below = True
            if h_vpd is not None and h_vpd > 0:
                compared_any = True
                if views_per_day < h_vpd * 0.5:
                    exposure_below = True

        if target_baseline:
            t_label = target_baseline["target_label"] or "configured firm target"
            target_parts = []
            if target_baseline["min_save_rate"] is not None:
                target_parts.append(f"min save rate {_fmt_pct(target_baseline['min_save_rate'])}")
                if save_rate is not None:
                    compared_any = True
                    if save_rate < target_baseline["min_save_rate"]:
                        save_below = True
            if target_baseline["min_inquiry_per_view_rate"] is not None:
                target_parts.append(
                    f"min inquiries/view {_fmt_pct(target_baseline['min_inquiry_per_view_rate'])}"
                )
                if inquiry_per_view is not None:
                    compared_any = True
                    if inquiry_per_view < target_baseline["min_inquiry_per_view_rate"]:
                        inquiry_below = True
            if target_baseline["min_inquiry_per_save_rate"] is not None:
                target_parts.append(
                    f"min inquiries/save {_fmt_pct(target_baseline['min_inquiry_per_save_rate'])}"
                )
                if inquiry_per_save is not None:
                    compared_any = True
                    if inquiry_per_save < target_baseline["min_inquiry_per_save_rate"]:
                        inquiry_below = True
            if target_baseline["min_views_per_day"] is not None:
                target_parts.append(f"min {target_baseline['min_views_per_day']} views/day")
                compared_any = True
                if views_per_day < target_baseline["min_views_per_day"]:
                    exposure_below = True
            proven_facts.append(f"Evaluated against {t_label}: {', '.join(target_parts)}.")

        if benchmark_source == "none":
            not_proven.append(
                "No comparable firm history or configured target was supplied, so an expected "
                "call or inquiry count cannot be established from this data alone."
            )
            if m.saves > 0 and inquiries == 0:
                funnel_stage = "inquiry_conversion_stage"
                proven_facts.append(
                    f"Listing generated {m.saves} saves from {m.views} views, with 0 attributed "
                    "inquiries recorded in the same window."
                )
            elif m.saves == 0 and inquiries == 0:
                funnel_stage = "interest_stage"
                proven_facts.append(
                    f"Listing generated {m.views} views with 0 saves and 0 attributed inquiries."
                )
            else:
                funnel_stage = "benchmark_required"
        elif not compared_any:
            not_proven.append(
                "The supplied benchmark could not be evaluated against the current metrics "
                "(for example, an inquiries-per-save target with 0 saves), so on-track status "
                "is not proven."
            )
            if channel_defects:
                funnel_stage = "inquiry_conversion_stage"
            else:
                funnel_stage = "benchmark_required"
        else:
            if inquiry_below and not save_below:
                funnel_stage = "inquiry_conversion_stage"
            elif save_below:
                funnel_stage = "interest_stage"
            elif exposure_below:
                funnel_stage = "exposure_stage"
            elif channel_defects:
                funnel_stage = "inquiry_conversion_stage"
            else:
                funnel_stage = "on_track"

        # Always state what rates alone do not prove.
        if funnel_stage in ("inquiry_conversion_stage", "interest_stage", "exposure_stage"):
            if not channel_defects:
                not_proven.append(
                    "Conversion rates alone do not prove the root cause (for example, a broken "
                    "phone number, un-tracked direct calls, pricing friction, or property "
                    "disclosures must be verified directly)."
                )
            else:
                not_proven.append(
                    "While the verified channel defect is proven, rates alone do not prove whether "
                    "additional market or pricing factors are also suppressing inquiries."
                )

        # Concrete fixes (for verified defects) and checks (for hypotheses).
        for defect in channel_defects:
            recommendations.append({
                "priority": "high",
                "kind": "fix",
                "title": defect["fix_title"],
                "detail": defect["fix_detail"],
            })

        if funnel_stage == "inquiry_conversion_stage":
            if not channel_defects:
                recommendations.append({
                    "priority": "high",
                    "kind": "check",
                    "title": "Test listing phone routing and inquiry form end-to-end",
                    "detail": (
                        "Place a live call to the published listing number and submit a test "
                        "portal inquiry to rule out misrouted calls, dead tracking numbers, or "
                        "broken CRM lead capture."
                    ),
                })
            recommendations.append({
                "priority": "medium",
                "kind": "check",
                "title": "Audit un-tracked inquiry channels",
                "detail": (
                    "Check whether buyer calls or messages went directly to an agent cell number "
                    "or inbox outside the attributed tracking source."
                ),
            })
            recommendations.append({
                "priority": "medium",
                "kind": "check",
                "title": "Review call-to-action, disclosures, and showing instructions",
                "detail": (
                    "Inspect listing remarks, showing windows, HOA/property disclosures, and "
                    "price positioning for friction that stops saving buyers from reaching out."
                ),
            })
        elif funnel_stage == "interest_stage":
            recommendations.append({
                "priority": "high",
                "kind": "check",
                "title": "Audit lead photo, headline, and list price against comps",
                "detail": (
                    "Compare the hero photo, first 3 images, and list price against active "
                    "competing listings in the same band to identify why viewers are not saving."
                ),
            })
        elif funnel_stage == "exposure_stage":
            recommendations.append({
                "priority": "high",
                "kind": "check",
                "title": "Audit portal syndication, search filters, and price band",
                "detail": (
                    "Verify the listing is syndicated cleanly across portals and check whether "
                    "price or property attributes fall outside common buyer search filters."
                ),
            })
        elif funnel_stage == "on_track":
            recommendations.append({
                "priority": "low",
                "kind": "check",
                "title": "Maintain current listing channel and monitor next window",
                "detail": (
                    "Observed save and inquiry conversion meet the supplied baseline. Re-check "
                    "after the next 7-day window."
                ),
            })

        if benchmark_source == "none":
            recommendations.append({
                "priority": "medium",
                "kind": "data_gap",
                "title": "Supply comparable firm history or a configured target",
                "detail": (
                    "Provide 3 to 5 comparable listings from the firm's history or set a firm "
                    "conversion target so future diagnoses can quantify expected inquiry range."
                ),
            })

        if not request.attribution_notes:
            recommendations.append({
                "priority": "low",
                "kind": "data_gap",
                "title": "Document attribution method for views, saves, and inquiries",
                "detail": (
                    "Record how calls and form leads are tied to this listing so missing "
                    "attribution is distinguishable from low buyer demand."
                ),
            })

    # Non-executing DealFlow proposed_actions (matching services/actions.py schema).
    if recommendations and funnel_stage != "on_track":
        top = recommendations[0]
        task_payload: dict[str, Any] = {
            "title": f"{top['title']} ({listing_name})"[:300],
            "due_in_days": 1 if top["priority"] == "high" else 3,
        }
        if deal_record:
            task_payload["deal_id"] = str(deal_record["id"])
        proposed_actions.append({
            "type": "create_task",
            "label": f"Create task: {task_payload['title'][:50]}",
            "payload": task_payload,
        })

    summary = _build_summary(
        listing_name=listing_name,
        funnel_stage=funnel_stage,
        observed=observed_metrics,
        benchmark_source=benchmark_source,
        history_baseline=history_baseline,
        channel_defects=channel_defects,
        recommendations=recommendations,
    )

    return {
        "org_id": org_id,
        "listing_id": request.listing_id,
        "deal_id": str(deal_record["id"]) if deal_record else None,
        "label": listing_name,
        "source_system": request.source_system,
        "funnel_stage": funnel_stage,
        "channel_defect_detected": bool(channel_defects),
        "observed_metrics": observed_metrics,
        "benchmark": benchmark,
        "proven_facts": proven_facts,
        "not_proven": not_proven,
        "recommended_checks_and_fixes": recommendations,
        "proposed_actions": proposed_actions,
        "summary": summary,
    }


def _build_summary(
    *,
    listing_name: str,
    funnel_stage: FunnelStage,
    observed: dict[str, Any],
    benchmark_source: BenchmarkSource,
    history_baseline: Optional[dict[str, Any]],
    channel_defects: list[dict[str, str]],
    recommendations: list[dict[str, Any]],
) -> str:
    base = (
        f"{listing_name} recorded {observed['views']} views, {observed['saves']} saves "
        f"({_fmt_pct(observed['save_rate'])}), and {observed['inquiries']} attributed inquiries "
        f"over {observed['window_days']} days. "
    )
    if funnel_stage == "attribution_mismatch":
        return base + "Counts violate the funnel order, so reconcile attribution before acting."
    if funnel_stage == "insufficient_data":
        return base + "No views were recorded in this window, so verify syndication and tracking first."
    if funnel_stage == "benchmark_required":
        return (
            base
            + "No firm comparable history or configured target was supplied, so performance "
            "cannot be benchmarked yet."
        )
    if funnel_stage == "on_track":
        return base + "Conversion is on track against the supplied firm baseline."

    stage_text = {
        "inquiry_conversion_stage": "Drop-off is at the inquiry conversion stage (saves to inquiries). ",
        "interest_stage": "Drop-off is at the interest stage (views to saves). ",
        "exposure_stage": "Constraint is at the exposure stage (view volume). ",
    }[funnel_stage]

    bench_text = ""
    if history_baseline:
        exp_v = history_baseline["implied_expected_inquiries_from_views"]
        exp_s = history_baseline["implied_expected_inquiries_from_saves"]
        bench_text = (
            f"Firm comparable history ({history_baseline['comparable_count']} listings) implies "
            f"{exp_v} inquiries from views and {exp_s} from saves. "
        )
    elif benchmark_source == "none":
        bench_text = "No firm baseline was supplied, so expected inquiry count is not established. "

    if channel_defects:
        cause_text = "A verified channel check confirmed a routing defect. "
    else:
        cause_text = "Rates alone do not prove root cause. "

    next_step = f"Next step: {recommendations[0]['title']}." if recommendations else ""
    return (base + stage_text + bench_text + cause_text + next_step).strip()


def run_listing_conversion_skill(
    org_id: str,
    payload: dict[str, Any],
    *,
    verify_deal_fn: Optional[Callable[[str, str], Optional[dict[str, Any]]]] = None,
) -> dict[str, Any]:
    """Entry point for parent COO chat dispatch or other in-process callers."""
    request = ListingConversionRequest.model_validate(payload)
    return diagnose_listing_conversion(org_id, request, verify_deal_fn=verify_deal_fn)
