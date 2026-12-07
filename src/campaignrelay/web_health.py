"""Normalize bounded Website Health reads without mixing lab and field evidence."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from http.client import HTTPSConnection, HTTPException
import json
import math
import re
from typing import Literal
from urllib.parse import urlencode

from campaignrelay.site_health import Device, Finding, summarize_lighthouse

TARGET = "https://brushbeats.ca/"
Provider = Literal["pagespeed", "crux"]
Coverage = Literal["complete", "partial", "unavailable"]
Transport = Callable[[str, str, str, str, bytes | None, int], tuple[int, Mapping[str, object]]]
LAB_METRICS = {
    "fcp_ms": "first-contentful-paint",
    "lcp_ms": "largest-contentful-paint",
    "speed_index_ms": "speed-index",
    "tbt_ms": "total-blocking-time",
    "cls": "cumulative-layout-shift",
}
FIELD_METRICS = {
    "lcp_ms": "largest_contentful_paint",
    "inp_ms": "interaction_to_next_paint",
    "cls": "cumulative_layout_shift",
}
FORM_FACTORS = {"mobile": "PHONE", "desktop": "DESKTOP"}
CATEGORIES = ("performance", "accessibility", "best-practices", "seo")


@dataclass(frozen=True)
class Evidence:
    source: Literal["local_lighthouse", "pagespeed_v5", "crux_v1"]
    kind: Literal["lab", "field"]
    device: Device
    url: str
    coverage: Coverage
    metrics: dict[str, float]
    measured_at: str | None = None
    period: tuple[str, str] | None = None
    percentile: int | None = None
    version: str | None = None
    scores: dict[str, float] = field(default_factory=dict)
    findings: tuple[Finding, ...] = ()


@dataclass(frozen=True)
class Outcome:
    status: Literal["ok", "no_data", "denied", "quota", "timeout", "failed", "invalid"]
    http_status: int | None = None
    evidence: Evidence | None = None


@dataclass(frozen=True)
class Recommendation:
    priority: Literal["high", "medium", "low"]
    title: str
    evidence: str
    developer_prompt: str


def _object(value: object) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise ValueError("Expected object")
    return value


def _metric(value: object, *, decimal_string: bool = False) -> float | None:
    if decimal_string and isinstance(value, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        value = float(value)
    if type(value) in (int, float) and isinstance(value, (int, float)) and 0 <= value < math.inf:
        return float(value)
    return None


def normalize_lab(artifact: Mapping[str, object], url: str, device: Device, *,
                  remote: bool = False, local_fixture: bool = False) -> Evidence:
    summary = summarize_lighthouse(artifact, url, device, local_fixture=local_fixture and not remote)
    timestamp = artifact.get("fetchTime")
    if not isinstance(timestamp, str) or datetime.fromisoformat(timestamp).utcoffset() is None:
        raise ValueError("Lighthouse measurement time must include a time zone")
    audits = _object(artifact.get("audits"))
    metrics = {}
    for key, name in LAB_METRICS.items():
        audit = _object(audits.get(name, {}))
        number = _metric(audit.get("numericValue"))
        unit = "unitless" if key == "cls" else "millisecond"
        if number is not None and audit.get("numericUnit") == unit:
            metrics[key] = number
    coverage: Coverage = "partial" if metrics or summary.scores else "unavailable"
    if len(metrics) == len(LAB_METRICS) and len(summary.scores) == len(CATEGORIES):
        coverage = "complete"
    return Evidence(
        "pagespeed_v5" if remote else "local_lighthouse", "lab", device, url, coverage,
        metrics, measured_at=timestamp, version=summary.version, scores=summary.scores,
        findings=summary.findings,
    )


def _day(value: object) -> date:
    parts = _object(value)
    year, month, day = (parts.get(key) for key in ("year", "month", "day"))
    if not all(type(item) is int for item in (year, month, day)):
        raise ValueError("Invalid collection date")
    assert isinstance(year, int) and isinstance(month, int) and isinstance(day, int)
    return date(year, month, day)


def normalize_crux(payload: Mapping[str, object], url: str, device: Device) -> Evidence:
    record = _object(payload.get("record"))
    key = _object(record.get("key"))
    if key.get("url") != url or "origin" in key or key.get("formFactor") != FORM_FACTORS[device]:
        raise ValueError("Unexpected CrUX scope")
    period = _object(record.get("collectionPeriod"))
    first, last = _day(period.get("firstDate")), _day(period.get("lastDate"))
    if (last - first).days != 27:
        raise ValueError("Unexpected CrUX collection window")
    response_metrics = _object(record.get("metrics", {}))
    metrics = {}
    for metric, name in FIELD_METRICS.items():
        item = _object(response_metrics.get(name, {}))
        number = _metric(_object(item.get("percentiles", {})).get("p75"), decimal_string=metric == "cls")
        if number is not None:
            metrics[metric] = number
    coverage: Coverage = "partial" if metrics else "unavailable"
    if len(metrics) == len(FIELD_METRICS):
        coverage = "complete"
    return Evidence("crux_v1", "field", device, url, coverage, metrics,
                    period=(first.isoformat(), last.isoformat()), percentile=75)


def _https_json(host: str, path: str, method: str, key: str,
                body: bytes | None, timeout: int) -> tuple[int, Mapping[str, object]]:
    connection = HTTPSConnection(host, timeout=timeout)
    try:
        headers = {"X-Goog-Api-Key": key, "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        if response.status not in (200, 404):
            return response.status, {}
        limit = 16 * 1024 * 1024
        raw = response.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("Provider response too large")
        try:
            return response.status, _object(json.loads(raw))
        except (ValueError, UnicodeError):
            return response.status, {}
    finally:
        connection.close()


def read_evidence(provider: Provider, device: Device, key: str,
                  *, transport: Transport = _https_json) -> Outcome:
    if provider not in ("pagespeed", "crux") or device not in FORM_FACTORS:
        raise ValueError("Unsupported Website Health scope")
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,128}", key):
        raise ValueError("Invalid API key format")
    try:
        if provider == "pagespeed":
            query = urlencode({"url": TARGET, "strategy": device, "category": CATEGORIES}, doseq=True)
            code, payload = transport("pagespeedonline.googleapis.com",
                                      "/pagespeedonline/v5/runPagespeed?" + query, "GET", key, None, 90)
        else:
            body = json.dumps({"url": TARGET, "formFactor": FORM_FACTORS[device],
                               "metrics": list(FIELD_METRICS.values())}).encode()
            code, payload = transport("chromeuxreport.googleapis.com", "/v1/records:queryRecord",
                                      "POST", key, body, 10)
    except TimeoutError:
        return Outcome("timeout")
    except (OSError, HTTPException):
        return Outcome("failed")
    except ValueError:
        return Outcome("invalid")
    if code == 429:
        return Outcome("quota", code)
    if code in (401, 403):
        return Outcome("denied", code)
    error = payload.get("error")
    if (provider == "crux" and code == 404 and isinstance(error, dict)
            and error.get("status") == "NOT_FOUND" and error.get("code") == 404
            and error.get("message") == "chrome ux report data not found"):
        return Outcome("no_data", code, Evidence("crux_v1", "field", device, TARGET, "unavailable", {},
                                                 percentile=75))
    if code != 200:
        return Outcome("failed", code)
    try:
        evidence = (normalize_lab(_object(payload.get("lighthouseResult")), TARGET, device, remote=True)
                    if provider == "pagespeed" else normalize_crux(payload, TARGET, device))
    except (TypeError, ValueError, OverflowError):
        return Outcome("invalid", code)
    return Outcome("ok", code, evidence)


FIELD_ACTIONS = {
    "lcp_ms": (2500, 4000, "Improve the largest paint",
               "Trace the LCP element and reduce render or resource delay."),
    "inp_ms": (200, 500, "Improve interaction responsiveness",
               "Profile slow interactions and split long tasks or simplify event handlers."),
    "cls": (0.1, 0.25, "Stabilize the layout",
            "Reserve space for media and late content, and verify font fallback sizing."),
}


def recommendations(*records: Evidence) -> tuple[Recommendation, ...]:
    actions = []
    for record in records:
        if record.kind == "field":
            for metric, (good, poor, title, prompt) in FIELD_ACTIONS.items():
                value = record.metrics.get(metric)
                if value is not None and value > good:
                    priority: Literal["high", "medium"] = "high" if value > poor else "medium"
                    actions.append(Recommendation(
                        priority, title, f"CrUX {record.device} URL-level p75 {metric}={value:g}",
                        f"{prompt} Compare the same device and URL in a later CrUX collection window.",
                    ))
        else:
            actions.extend(Recommendation(
                "medium" if finding.audit in ("label", "robots-txt") else "low",
                finding.title, f"{record.source} {record.device} audit: {finding.audit}",
                finding.developer_prompt,
            ) for finding in record.findings)
    order = {"high": 0, "medium": 1, "low": 2}
    return tuple(sorted(actions, key=lambda item: order[item.priority]))
