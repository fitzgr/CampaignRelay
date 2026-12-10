"""Versioned adapters for authorized local report formats."""
from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
import math
import re
from typing import Any
from zoneinfo import ZoneInfo

from campaignrelay.intelligence_evidence import LAB_METRICS, SEMANTICS
from campaignrelay.private_discoverability import ADAPTER, normalize_discoverability, utc
from campaignrelay.site_health import public_url
from campaignrelay.web_health import normalize_lab

ADAPTERS = {
    "ga4-aggregate-v1": "ga4", "stage-d-ads-v1": "ads",
    "search-console-aggregate-v1": "search_console", "lighthouse-json-v1": "lighthouse",
    "pagespeed-normalized-v1": "pagespeed", "crux-normalized-v1": "crux",
}
LAB_SCORES = {
    "accessibility": "lab_accessibility_score", "performance": "lab_performance_score",
    "best-practices": "lab_best_practices_score", "seo": "lab_seo_score",
}
FIELD = {"lcp_ms": "field_p75_lcp_ms", "inp_ms": "field_p75_inp_ms", "cls": "field_p75_cls"}
LAB_FINDINGS = {
    "robots-txt", "label", "document-title", "meta-description", "largest-contentful-paint",
    "cumulative-layout-shift", "total-blocking-time",
}


def timestamp(value: str) -> datetime:
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("Offset is required")
    return instant


def days(value: Any) -> list[str] | None:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("Expected inclusive date range")
    start, end = (date.fromisoformat(item) for item in value)
    if start > end:
        raise ValueError("Invalid inclusive date range")
    return [start.isoformat(), end.isoformat()]


def _check_metrics(source: str, metrics: dict[str, Any], coverage: str) -> None:
    if (not isinstance(metrics, dict) or not metrics.keys() <= SEMANTICS[source]
            or coverage not in {"complete", "partial", "unavailable"}
            or (coverage == "unavailable") != (not metrics)):
        raise ValueError("Invalid evidence coverage or metrics")
    if source == "crux" and coverage == "complete" and metrics.keys() != SEMANTICS["crux"]:
        raise ValueError("Incomplete CrUX metrics")
    for key, value in metrics.items():
        if (type(value) not in (int, float) or not math.isfinite(value) or value < 0
                or ((key.endswith(("_score", "_rate")) or key == "organic_ctr") and value > 1)
                or (key in {"sessions", "configured_goal_events", "ad_clicks", "ad_cost_micros",
                            "organic_clicks", "organic_impressions"} and type(value) is not int)):
            raise ValueError("Invalid metric value")


def _aggregate(source: str, report: dict[str, Any], scope: dict[str, str]) -> dict[str, Any]:
    if type(report.get("schema_version")) is not int or report["schema_version"] != 1:
        raise ValueError("Unsupported aggregate report version")
    if source != "ads":
        if report["source"] != source or report["scope"] != scope:
            raise ValueError("Aggregate scope mismatch")
        binding = report["binding"]
        keys = {"property_id", "stream_id"} if source == "ga4" else {"property", "search_type"}
        if (not isinstance(binding, dict) or set(binding) != keys
                or any(not isinstance(value, str) or not value for value in binding.values())):
            raise ValueError("Invalid aggregate provider binding")
        if source == "ga4" and any(not item.isascii() or not item.isdecimal() for item in binding.values()):
            raise ValueError("Invalid GA4 property or stream")
        if source == "search_console" and (not public_url(binding["property"]) or binding["search_type"] != "web"):
            raise ValueError("Expected scoped Web search evidence")
        return {key: report[key] for key in (
            "binding", "coverage", "metrics", "period", "reporting_timezone", "retrieved_at",
        )}

    approved_scope = report["scope"]
    provenance = report["provenance"]
    if (any(approved_scope[key] != value for key, value in scope.items())
            or provenance["provider"] != "Google Ads" or provenance["method"] != "GoogleAdsService.Search"
            or provenance["project_id"] != "campaignrelay-ads-reporting"
            or provenance["api_version"] != "v26" or provenance["sdk_version"] != "34.0.0"
            or provenance["aggregation"] != "one campaign, unsegmented"
            or report["search_attempts"] != 2 or report["period"]["inclusive"] is not True
            or not re.fullmatch(r"[0-9]{10}", approved_scope["customer_id"])
            or not re.fullmatch(r"[1-9][0-9]{0,18}", approved_scope["campaign_id"])
            or not re.fullmatch(r"[A-Z]{3}", report["currency"])):
        raise ValueError("Unexpected Stage D provenance")
    state = (report["status"], report["completeness"])
    if state == ("complete", "aggregate_returned"):
        metrics = {dest: report["metrics"][src] for src, dest in (
            ("clicks", "ad_clicks"), ("conversions", "ads_conversions"), ("cost_micros", "ad_cost_micros"),
        )}
    elif state == ("empty", "no_aggregate_returned") and all(
        report["metrics"][key] is None for key in ("clicks", "conversions", "cost_micros")
    ):
        metrics = {}
    else:
        raise ValueError("Unexpected Stage D coverage")
    period = report["period"]
    if (date.fromisoformat(period["end"]) - date.fromisoformat(period["start"])).days != 6:
        raise ValueError("Unexpected Stage D period")
    return {
        "binding": {key: approved_scope[key] for key in ("customer_id", "campaign_id")},
        "coverage": "complete" if metrics else "unavailable", "metrics": metrics,
        "currency": report["currency"], "period": [period["start"], period["end"]],
        "reporting_timezone": period["time_zone"], "retrieved_at": provenance["retrieved_at_utc"],
        "version": provenance["api_version"],
    }


def _website(source: str, report: dict[str, Any], approval: dict[str, Any]) -> dict[str, Any]:
    expected = approval["binding"]
    if not public_url(expected["url"]) or expected["device"] not in {"mobile", "desktop"}:
        raise ValueError("Invalid approved page scope")
    if source == "lighthouse":
        evidence = asdict(normalize_lab(report, expected["url"], expected["device"]))
    else:
        evidence = report["evidence"]
    if evidence["url"] != expected["url"] or evidence["device"] != expected["device"]:
        raise ValueError("Page scope mismatch")
    coverage = evidence["coverage"]
    if source == "crux":
        if evidence["source"] != "crux_v1" or evidence["kind"] != "field" or evidence["percentile"] != 75:
            raise ValueError("Unexpected field provenance")
        metrics = {FIELD[key]: value for key, value in evidence["metrics"].items()}
        period = days(evidence["period"])
        if (period is None and coverage != "unavailable") or (period is not None and
                (date.fromisoformat(period[1]) - date.fromisoformat(period[0])).days != 27):
            raise ValueError("Unexpected field window")
        return {"binding": expected, "coverage": coverage, "metrics": metrics, "period": period,
                "reporting_timezone": "Etc/GMT+8" if period else None, "version": "v1",
                "retrieved_at": approval["observed_at"], "time_provenance": "operator receipt"}

    source_name = "local_lighthouse" if source == "lighthouse" else "pagespeed_v5"
    if (evidence["source"] != source_name or evidence["kind"] != "lab"
            or evidence["period"] is not None or evidence["percentile"] is not None
            or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", evidence["version"])):
        raise ValueError("Unexpected lab provenance")
    # Legacy local reports may include text snippets. Only fixed audit IDs survive.
    findings = [item["audit"] for item in evidence["findings"] if item["audit"] in LAB_FINDINGS]
    metrics = {f"lab_{key}": value for key, value in evidence["metrics"].items()}
    metrics.update({LAB_SCORES[key]: value for key, value in evidence["scores"].items()})
    if not metrics.keys() <= LAB_METRICS:
        raise ValueError("Unexpected lab metric")
    if (coverage == "complete") != (metrics.keys() == LAB_METRICS):
        raise ValueError("Lab coverage does not match the returned metrics")
    seen = timestamp(evidence["measured_at"])
    return {"binding": expected, "coverage": coverage, "metrics": metrics,
            "period": [seen.date().isoformat()] * 2, "reporting_timezone": None,
            "version": evidence["version"], "retrieved_at": evidence["measured_at"], "findings": findings}


def normalize(report: dict[str, Any], approval: dict[str, Any], now: datetime) -> dict[str, Any]:
    if approval["adapter"] == ADAPTER:
        scope = approval["scope"]
        if scope["environment"] != "development":
            raise ValueError("Private discoverability ingestion is development-only")
        discovery = normalize_discoverability(report, "dev", now)
        if (discovery["scope"] != approval.get("capture_scope", scope) or discovery["binding"] != approval["binding"]
                or discovery["period"] != days(approval["period"])
                or utc(discovery["source_retain_until"]) != timestamp(approval["retain_until"])):
            raise ValueError("Discoverability report differs from its approved binding or retention")
        return discovery | {"capture_scope": discovery["scope"], "scope": scope}
    source = ADAPTERS[approval["adapter"]]
    scope = approval["scope"]
    if source in {"ga4", "ads", "search_console"}:
        result = _aggregate(source, report, scope)
    else:
        if not isinstance(approval["binding"], dict) or set(approval["binding"]) != {"url", "device"}:
            raise ValueError("Unexpected page binding")
        result = _website(source, report, approval)
    result["period"] = days(result["period"])
    if (result["binding"] != approval["binding"] or result["period"] != days(approval["period"])
            or result.get("currency") != approval.get("currency")):
        raise ValueError("Evidence differs from approved provider scope")
    if source in {"ga4", "ads", "search_console"}:
        if result["period"] is None:
            raise ValueError("Aggregate period required")
        ZoneInfo(result["reporting_timezone"])
        if result["reporting_timezone"] != approval["reporting_timezone"]:
            raise ValueError("Unexpected reporting time zone")
    _check_metrics(source, result["metrics"], result["coverage"])
    retrieved = timestamp(result["retrieved_at"])
    if retrieved > now or (result["period"] and result["period"][1] > retrieved.date().isoformat()):
        raise ValueError("Evidence timestamp is inconsistent")
    return result | {"source": source, "scope": scope, "origin": "verified",
                     "adapter": approval["adapter"], "time_provenance": result.get("time_provenance", "artifact")}
