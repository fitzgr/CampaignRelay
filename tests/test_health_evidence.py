from dataclasses import replace
from datetime import date, datetime, timezone

import pytest

from campaignrelay.ads_trial import AdsScope
from campaignrelay.intelligence_evidence import Evidence, review_evidence
from campaignrelay.site_health import public_url, summarize_lighthouse

URL = "https://approved.example.org/landing"


def artifact():
    return {
        "requestedUrl": URL, "finalDisplayedUrl": URL, "lighthouseVersion": "13.0.0",
        "configSettings": {"formFactor": "mobile"},
        "categories": {"performance": {"score": 0.8}, "seo": {"score": 1}},
        "audits": {
            "label": {"score": 0, "details": {"secret": "untrusted-data"}},
            "document-title": {"score": 1},
            "unrecognized": {"score": 0, "title": "untrusted-data"},
        },
    }


def test_lighthouse_summary_emits_only_reviewed_lab_evidence():
    report = summarize_lighthouse(artifact(), URL, "mobile")
    assert report.scores == {"performance": 0.8, "seo": 1}
    assert report.field == "unavailable"
    assert [finding.audit for finding in report.findings] == ["label"]
    assert "keyboard and screen-reader" in report.findings[0].developer_prompt
    assert "untrusted-data" not in repr(report)


@pytest.mark.parametrize("updates", [
    {"finalDisplayedUrl": "https://other.example.org/"}, {"runtimeError": {"message": "error"}},
    {"configSettings": {"formFactor": "desktop"}}, {"lighthouseVersion": "untrusted-data"},
])
def test_rejected_audit_artifacts(updates):
    with pytest.raises(ValueError):
        summarize_lighthouse(artifact() | updates, URL, "mobile")


@pytest.mark.parametrize("url", [
    "https://127.0.0.1/", "https://[::1]/", "https://local.internal/",
    "https://user@approved.example.org/landing", URL + "?", URL + "#", URL + "?a=b",
    "https://approved.example.org/%2e%2e/", "http://approved.example.org/",
])
def test_unsafe_audit_url_is_rejected(url):
    assert not public_url(url)


SCOPE = AdsScope("tenant", "app", "development")
NOW = datetime(2026, 12, 6, tzinfo=timezone.utc)


def evidence(source="search_console", metric="organic_clicks", **changes):
    values = dict(scope=SCOPE, source=source, origin="measured", coverage="complete", metric=metric,
                  value=14, start=date(2026, 11, 25), end=date(2026, 12, 1), retrieved_at=NOW,
                  reporting_timezone="America/Toronto")
    return Evidence(**(values | changes))


def test_cross_provider_contract_preserves_semantics_and_origins():
    organic = evidence()
    ads = evidence("ads", "ad_clicks", start=date(2026, 11, 24))
    ga4 = evidence("ga4", "sessions")
    fixture = evidence("lighthouse", "lab_cls", origin="fixture", context="lab_mobile", value=0.15)
    partial = evidence("ads", "ads_conversions", coverage="partial")
    estimate = evidence("simulation", "estimated_clicks", origin="hypothetical")
    review = review_evidence(SCOPE, (organic, ads, ga4, fixture, partial, estimate), mode="measured")
    assert review.available == (organic, ads, ga4)
    assert len(review.limitations) == 3


def test_incompatible_metrics_and_cross_scope_fail_closed():
    with pytest.raises(ValueError):
        evidence("ga4", "organic_clicks")
    with pytest.raises(ValueError):
        evidence("simulation", "estimated_clicks")
    with pytest.raises(ValueError):
        evidence("lighthouse", "lab_lcp_ms", context="field_mobile")
    with pytest.raises(ValueError):
        review_evidence(SCOPE, (replace(evidence(), scope=AdsScope("tenant", "app", "production")),), mode="measured")


def test_pagespeed_is_a_distinct_lab_source_with_bounded_scores():
    remote = evidence("pagespeed", "lab_performance_score", context="lab_mobile", value=0.95)
    local = evidence("lighthouse", "lab_performance_score", context="lab_mobile", value=0.88)
    review = review_evidence(SCOPE, (remote, local), mode="measured")
    assert [item.source for item in review.available] == ["pagespeed", "lighthouse"]
    with pytest.raises(ValueError):
        replace(remote, context="field_mobile")
    with pytest.raises(ValueError):
        replace(remote, value=95)
