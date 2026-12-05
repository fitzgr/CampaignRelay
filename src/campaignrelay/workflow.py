"""Typed fixture connectors and tenant-scoped readiness composition."""
from __future__ import annotations

import json
from datetime import date, timedelta
from importlib.resources import files
from typing import Any, Protocol, cast

from pydantic import BaseModel


class DateWindow(BaseModel):
    start: date
    end: date


class GA4Connector(Protocol):
    def read(self, workspace: dict[str, Any], window: DateWindow) -> dict[str, Any]: ...


class AdsConnector(Protocol):
    def read(self, workspace: dict[str, Any], window: DateWindow) -> dict[str, Any]: ...


class SearchConsoleConnector(Protocol):
    def read(self, workspace: dict[str, Any], window: DateWindow) -> dict[str, Any]: ...


class FixtureGA4:
    def read(self, workspace: dict[str, Any], window: DateWindow) -> dict[str, Any]:
        return {**workspace["ga4"], "window": window.model_dump(mode="json"), "source": "GA4 (synthetic fixture)"}


class FixtureAds:
    def read(self, workspace: dict[str, Any], window: DateWindow) -> dict[str, Any]:
        return {**workspace["ads"], "window": window.model_dump(mode="json"), "source": "Google Ads (synthetic fixture)"}


class FixtureSearchConsole:
    def read(self, workspace: dict[str, Any], window: DateWindow) -> dict[str, Any]:
        return {**workspace["search_console"], "window": window.model_dump(mode="json"), "source": "Search Console (synthetic fixture)"}


def _fixtures() -> dict[str, dict[str, Any]]:
    return cast(dict[str, dict[str, Any]], json.loads(files("campaignrelay").joinpath("fixtures/workspaces.json").read_text(encoding="utf8")))


def _normalize(url: str) -> str:
    return url.rstrip("/").lower() + "/"


def build_report(slug: str, *, environment: str = "synthetic", property_ref: str | None = None,
                 search_property: str | None = None, window: DateWindow | None = None,
                 fixtures: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    data = (fixtures or _fixtures()).get(slug)
    if data is None:
        raise KeyError(slug)
    period = window or DateWindow(start=date(2026, 11, 1), end=date(2026, 11, 28))
    if period.end < period.start or period.end - period.start > timedelta(days=90):
        raise ValueError("date range must be ordered and no longer than 90 days")
    selected_property = property_ref or data["ga4"]["property_ref"]
    ga = FixtureGA4().read(data, period)
    ads = FixtureAds().read(data, period)
    organic = FixtureSearchConsole().read(data, period)
    findings: list[dict[str, str]] = []
    if environment != data["environment"]:
        ga["state"] = "incompatible_scope"
        ads["state"] = "incompatible_scope"
        findings.append({"state": "incompatible_scope", "hypothesis": "Requested environment does not match fixture evidence.", "evidence": "Fixture data is marked synthetic.", "next_check": "Select the synthetic environment."})
    elif selected_property != ga["property_ref"]:
        ga["state"] = "incompatible_scope"
        findings.append({"state": "incompatible_scope", "hypothesis": "Selected GA4 property differs from the workspace binding.", "evidence": "Tenant-bound property reference mismatch.", "next_check": "Bind a verified property to this workspace."})
    else:
        ga["state"] = "ready" if ga["connected"] else "unconnected"
    ga["declared_events"] = ga.pop("source_declared_events")
    ga["event_evidence"] = [{"event": e, "mapping": data["mapping"].get(e), "source_declared": e in ga["declared_events"], "observed": e in ga["observed_events"], "ga4_key_event": e in ga["key_events_marked"], "enabled_ads_conversion": e in ads["enabled_conversion_events"], "ads_goal_event": e in ads["goal_events"]} for e in sorted(set(ga["declared_events"] + ga["observed_events"] + ga["key_events_marked"] + ads["enabled_conversion_events"]))]
    ga["outcome_count"] = ga["key_events"]
    ads["state"] = "ready" if ads["connected"] else "unconnected"
    if ads.get("freshness_hours", 0) > 168:
        ads["state"] = "stale"
        findings.append({"state": "stale", "hypothesis": "Ads account evidence may no longer reflect the selected period.", "evidence": f"Fixture freshness is {ads['freshness_hours']} hours.", "next_check": "Refresh account, link and conversion setup evidence."})
    observed_conversions = ads.get("attributed_conversions")
    ads["cost_per_observed_conversion_micros"] = (
        ads["spend_micros"] // observed_conversions
        if isinstance(observed_conversions, int) and observed_conversions > 0
        else None
    )
    ads["spend"] = {"micros": ads["spend_micros"], "currency": ads["currency"]}
    ads["pacing"] = {"planning_limit_micros": 100_000_000 if slug == "brushbeats" else None, "elapsed_fraction": 1.0, "projected_spend_micros": ads["spend_micros"]}
    if ga["freshness_hours"] > 168:
        ga["state"] = "stale"
        findings.append({"state": "stale", "hypothesis": "GA4 activity may not reflect the selected period.", "evidence": f"Fixture freshness is {ga['freshness_hours']} hours.", "next_check": "Refresh the provider report and compare its timestamp."})
    if not ga["complete"]:
        findings.append({"state": "insufficient_evidence", "hypothesis": "The event profile may omit relevant outcomes.", "evidence": "GA4 fixture marks event coverage incomplete.", "next_check": "Review event coverage and validate BrushBeats events in provider reports."})
    organic["state"] = "unconnected" if not organic["connected"] else "ready"
    organic.setdefault("pages", [])
    organic.setdefault("queries", [])
    organic.setdefault("total_clicks", 0)
    organic.setdefault("total_impressions", 0)
    if organic["connected"]:
        organic["selected_property"] = organic.get("property")
        expected_search_property = "sc-domain:" + data["site"].removeprefix("https://")
        organic["selected_property"] = search_property or organic["property"]
        organic["state"] = "ready" if organic["property"] == expected_search_property and organic["selected_property"] == expected_search_property else "incompatible_scope"
        if organic.get("verified_site") != data["site"]:
            organic["state"] = "incompatible_scope"
            organic["comparison_state"] = "incompatible_site_binding"
        organic["window"] = period.model_dump(mode="json")
        if organic["window"] != {"start": organic.get("start"), "end": organic.get("end")}:
            organic["state"] = "incompatible_scope"
            organic["comparison_state"] = "incompatible_date_range"
        else:
            organic["comparison_state"] = "compatible"
        organic["query_coverage"] = "partial" if organic.get("query_coverage_partial") else "complete"
        organic["total_clicks"] = sum(r["clicks"] for r in organic["pages"])
        organic["total_impressions"] = sum(r["impressions"] for r in organic["pages"])
        sessions_by_page_device = {f"{_normalize(key.split('|')[0])}|{key.split('|')[1]}": value for key, value in ga.get("sessions_by_page_device", {}).items()}
        for row in organic["pages"]:
            row["normalized_page"] = _normalize(row["page"])
            row["matching_ga4_sessions"] = sessions_by_page_device.get(f"{row['normalized_page']}|{row['device']}")
            row["comparison_state"] = "compatible" if row["matching_ga4_sessions"] is not None else "insufficient_device_detail"
        if organic.get("freshness_hours", 0) > 168:
            organic["state"] = "stale"
        if organic["query_coverage_partial"]:
            findings.append({"state": "partial_coverage", "hypothesis": "The sample may understate search intent.", "evidence": "Search Console query fixture explicitly has partial coverage.", "next_check": "Review provider query coverage and avoid inferring demand from the sample alone."})
    else:
        organic["comparison_state"] = "unavailable"
    if ads["linked_property_ref"] != ga["property_ref"]:
        ads["state"] = "incompatible_scope"
        findings.append({"state": "incompatible_scope", "hypothesis": "Ads and GA4 links point to different properties.", "evidence": "Account link reference differs from selected GA4 property.", "next_check": "Confirm account linking in the provider UI."})
    return {"report_id": data["report_id"], "workspace_id": data["workspace_id"], "site": data["site"], "environment": data["environment"], "window": period.model_dump(mode="json"), "synthetic": True, "ga4": ga, "ads": ads, "search_console": organic, "findings": findings}


def validate_report_access(report_id: str, slug: str, fixtures: dict[str, dict[str, Any]] | None = None) -> bool:
    data = (fixtures or _fixtures()).get(slug)
    return bool(data and data["report_id"] == report_id)
