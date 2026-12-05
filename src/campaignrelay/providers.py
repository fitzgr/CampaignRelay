"""Explicit provider selection; fixture data is the default implementation."""
from __future__ import annotations

from typing import Any, Protocol

from campaignrelay.live_ga4 import build_live_report
from campaignrelay.workflow import DateWindow, build_report


class ReportRequest(Protocol):
    workspace: str
    environment: str | None
    property_ref: str | None
    search_property: str | None
    window: DateWindow


class AnalyticsProvider(Protocol):
    def report(self, request: ReportRequest) -> dict[str, Any]: ...


class SimulatedAnalyticsProvider:
    """Fixture-backed reports with no external provider calls."""

    def report(self, request: ReportRequest) -> dict[str, Any]:
        return build_report(
            request.workspace,
            environment=request.environment or "synthetic",
            property_ref=request.property_ref,
            search_property=request.search_property,
            window=request.window,
        )


class LiveGA4AnalyticsProvider:
    """Existing read-only BrushBeats Dev adapter, restricted by live report builder."""

    def report(self, request: ReportRequest) -> dict[str, Any]:
        if request.environment not in (None, "development"):
            raise ValueError("Live GA4 is restricted to the development environment")
        if request.search_property is not None:
            raise ValueError("Search Console selection is not available in live GA4 mode")
        return build_live_report(workspace=request.workspace, property_id=request.property_ref)


def select_analytics_provider(mode: str) -> AnalyticsProvider:
    """Select fixture (default) or explicitly requested live dev GA4 provider."""
    if mode == "fixture":
        return SimulatedAnalyticsProvider()
    if mode == "live":
        return LiveGA4AnalyticsProvider()
    raise ValueError("Provider mode must be fixture or live")
