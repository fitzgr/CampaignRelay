"""Deterministic cross-provider evidence contract shared by future web and MCP transport."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
import math
import re
from typing import Literal
from zoneinfo import ZoneInfo

from campaignrelay.ads_trial import AdsScope

Source = Literal["ga4", "ads", "search_console", "lighthouse", "pagespeed", "crux", "simulation"]
Coverage = Literal["complete", "partial", "unavailable"]
Origin = Literal["measured", "fixture", "hypothetical"]
LAB_METRICS = {"lab_lcp_ms", "lab_cls", "lab_accessibility_score", "lab_fcp_ms",
               "lab_speed_index_ms", "lab_tbt_ms", "lab_performance_score",
               "lab_best_practices_score", "lab_seo_score"}
LAB_CONTEXT = {"lab_mobile", "lab_desktop"}
SEMANTICS = {
    "ga4": {"sessions", "engagement_rate", "configured_goal_events"},
    "ads": {"ad_clicks", "ads_conversions", "ad_cost_micros"},
    "search_console": {"organic_clicks", "organic_impressions", "organic_ctr", "average_position"},
    "lighthouse": LAB_METRICS,
    "pagespeed": LAB_METRICS,
    "crux": {"field_p75_lcp_ms", "field_p75_inp_ms", "field_p75_cls"},
    "simulation": {"estimated_clicks", "estimated_conversions", "hypothetical_cost"},
}
CONTEXT = {"lighthouse": LAB_CONTEXT, "pagespeed": LAB_CONTEXT, "crux": {"field_mobile", "field_desktop"}}


@dataclass(frozen=True)
class Evidence:
    scope: AdsScope
    source: Source
    origin: Origin
    coverage: Coverage
    metric: str
    value: float | None = field(repr=False)
    start: date
    end: date
    retrieved_at: datetime
    reporting_timezone: str
    currency: str | None = None
    context: str = ""

    def __post_init__(self) -> None:
        if (
            self.metric not in SEMANTICS.get(self.source, set())
            or self.origin not in {"measured", "fixture", "hypothetical"}
            or (self.source == "simulation") != (self.origin == "hypothetical")
            or self.coverage not in {"complete", "partial", "unavailable"}
            or (self.value is None) != (self.coverage == "unavailable")
            or self.start > self.end
            or self.retrieved_at.utcoffset() is None
            or (self.metric in {"ad_cost_micros", "hypothetical_cost"}) != (self.currency is not None)
            or (self.currency is not None and not re.fullmatch(r"[A-Z]{3}", self.currency))
            or self.context not in CONTEXT.get(self.source, {""})
            or (self.value is not None and (not math.isfinite(self.value) or self.value < 0))
            or (self.metric.endswith(("_rate", "_score")) or self.metric == "organic_ctr")
            and self.value is not None and self.value > 1
        ):
            raise ValueError("Invalid evidence semantics")
        ZoneInfo(self.reporting_timezone)


@dataclass(frozen=True)
class EvidenceReview:
    available: tuple[Evidence, ...]
    limitations: tuple[str, ...]


def review_evidence(
    scope: AdsScope,
    evidence: tuple[Evidence, ...],
    *,
    mode: Literal["fixture", "measured"],
) -> EvidenceReview:
    """Group scoped facts without joins, derived attribution, or provider calls."""
    if mode not in ("fixture", "measured") or any(item.scope != scope for item in evidence):
        raise ValueError("Evidence scope denied")
    accepted = tuple(item for item in evidence if item.origin == mode and item.coverage == "complete")
    limitations = []
    if any(item.origin != mode for item in evidence):
        limitations.append("Other data origins were excluded from this evidence review.")
    if any(item.coverage != "complete" for item in evidence):
        limitations.append("Partial or unavailable evidence cannot substantiate an outcome.")
    if len({(item.start, item.end, item.reporting_timezone) for item in accepted}) > 1:
        limitations.append("Reporting windows differ. Interpret each observation within its own window.")
    return EvidenceReview(accepted, tuple(limitations))
