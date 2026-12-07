"""Offline, allowlisted Lighthouse report normalization and developer handoff."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from ipaddress import ip_address
import math
import re
from typing import Literal
from urllib.parse import urlsplit

Device = Literal["mobile", "desktop"]
_AUDITS = {
    "largest-contentful-paint": (
        "Slow largest contentful paint",
        "Inspect the LCP element and request timeline. Reduce image or server delay and retest."
    ),
    "cumulative-layout-shift": (
        "Layout shifts",
        "Reserve space for images, embeds and dynamic panels. Retest layout stability."
    ),
    "label": (
        "Form controls lack accessible labels",
        "Associate a visible label with each affected control and verify keyboard and screen-reader behavior."
    ),
    "document-title": (
        "Missing document title",
        "Add a concise, unique title matching the page intent. Verify the rendered document title."
    ),
    "meta-description": (
        "Missing meta description",
        "Add an accurate page summary and check the rendered head. Search snippets may still differ."
    ),
    "robots-txt": (
        "Invalid robots.txt",
        "Serve a valid plain-text robots file before application fallback routing and verify its crawl rules."
    ),
    "total-blocking-time": (
        "Main-thread blocking in the lab",
        "Inspect long tasks and defer nonessential scripts. Repeat the same lab run. This metric is not field INP."
    ),
}


def public_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    host = parsed.hostname or ""
    if (
        parsed.scheme != "https" or parsed.netloc != host or not parsed.path.startswith("/")
        or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.[a-z]{2,63}", host)
        or host.endswith((".local", ".localhost", ".internal", ".test", ".invalid", ".example"))
        or parsed.query or parsed.fragment or "?" in url or "#" in url
        or re.search(r"[\s\\%]", url)
        or any(segment in {".", ".."} for segment in parsed.path.split("/"))
    ):
        return False
    try:
        ip_address(host)
    except ValueError:
        return True
    return False


@dataclass(frozen=True)
class Finding:
    audit: str
    title: str
    resolution: str
    developer_prompt: str


@dataclass(frozen=True)
class LabReport:
    device: Device
    version: str
    scores: dict[str, float]
    findings: tuple[Finding, ...]
    field: Literal["unavailable"] = "unavailable"


def summarize_lighthouse(
    artifact: Mapping[str, object], approved_url: str, device: Device, *, local_fixture: bool = False
) -> LabReport:
    if local_fixture:
        allowed = approved_url == "http://127.0.0.1:8098/fixture.html"
    else:
        allowed = public_url(approved_url)
    if (
        not allowed or not isinstance(artifact, Mapping)
        or device not in ("mobile", "desktop") or artifact.get("runtimeError")
        or artifact.get("requestedUrl") != approved_url
        or (artifact.get("finalDisplayedUrl") or artifact.get("finalUrl")) != approved_url
    ):
        raise ValueError("Unexpected audit URL or runtime failure")
    settings = artifact.get("configSettings")
    version = artifact.get("lighthouseVersion")
    categories = artifact.get("categories")
    audits = artifact.get("audits")
    if (
        not isinstance(settings, dict) or settings.get("formFactor") != device
        or not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)
        or not isinstance(categories, dict) or not isinstance(audits, dict)
    ):
        raise ValueError("Unexpected audit report format")
    scores = {}
    for key in ("performance", "accessibility", "best-practices", "seo"):
        category = categories.get(key)
        score = category.get("score") if isinstance(category, dict) else None
        if isinstance(score, (float, int)) and not isinstance(score, bool) and 0 <= score <= 1:
            scores[key] = float(score)
    findings = []
    for key, (title, resolution) in _AUDITS.items():
        audit = audits.get(key)
        score = audit.get("score") if isinstance(audit, dict) else None
        if isinstance(score, (int, float)) and not isinstance(score, bool) and math.isfinite(score) and 0 <= score < 0.9:
            findings.append(Finding(
                key, title, resolution,
                f"Review the {device} Lighthouse lab finding '{title}' on the approved landing page. "
                f"{resolution} Keep the device profile and audit version constant and report before/after evidence.",
            ))
    return LabReport(device, version, scores, tuple(findings))
