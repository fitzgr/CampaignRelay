from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path

import pytest

from campaignrelay.private_evidence import assess, delete, import_artifact, purge
from campaignrelay.private_evidence_adapters import normalize
from campaignrelay.private_evidence_files import initialize, private_permissions

NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
SEEN = "2026-12-06T10:00:00+00:00"
SCOPE = dict(tenant="fixture-tenant", application="fixture-app", environment="development")
PERIOD = ["2026-11-28", "2026-12-04"]
DAY = ["2026-12-06", "2026-12-06"]
URL = "https://fixture.example.org/"
PAGE = dict(url=URL, device="mobile")


def aggregate(source, binding, metrics):
    return dict(schema_version=1, source=source, scope=SCOPE, binding=binding, coverage="complete",
                metrics=metrics, period=PERIOD, reporting_timezone="America/Toronto", retrieved_at=SEEN)


def approval(adapter, binding, period, **extra):
    return dict(schema_version=1, approved=True, adapter=adapter, scope=SCOPE, binding=binding,
                period=period, expires=(NOW + timedelta(minutes=10)).isoformat(),
                retain_until=(NOW + timedelta(days=1)).isoformat(), **extra)


def write(path: Path, payload):
    created = not path.exists()
    path.write_text(json.dumps(payload), encoding="utf-8")
    path.chmod(0o600)
    if created:
        private_permissions(path, create=True)


@pytest.fixture
def store(tmp_path):
    root = tmp_path / "protected"
    initialize(root)
    return root


def stage(root, name, report, grant):
    artifact = root / "inbox" / f"{name}.json"
    write(artifact, report)
    grant = grant | {"artifact": artifact.name, "sha256": sha256(artifact.read_bytes()).hexdigest()}
    write(root / "approvals" / f"{name}.json", grant)
    return grant["sha256"]


def ingest(store, name):
    return import_artifact(store, f"{name}.json", SCOPE["tenant"], SCOPE["application"], NOW)


def ga4():
    binding = dict(property_id="1234", stream_id="5678")
    return (aggregate("ga4", binding, {"configured_goal_events": 0, "sessions": 12}),
            approval("ga4-aggregate-v1", binding, PERIOD, reporting_timezone="America/Toronto"))


def crux():
    field = dict(source="crux_v1", kind="field", url=URL, device="mobile",
                 coverage="unavailable", metrics={}, period=None, percentile=75)
    return (dict(evidence=field), approval("crux-normalized-v1", PAGE, None, observed_at=SEEN))


def test_import_and_assess_keep_zero_missing_and_periods_distinct(store):
    report, grant = ga4()
    first = stage(store, "ga4", report, grant)
    field, field_grant = crux()
    stage(store, "crux", field, field_grant)
    assert ingest(store, "ga4") == first
    ingest(store, "crux")
    assess(store, SCOPE["tenant"], SCOPE["application"], NOW)
    result = json.loads((store / "assessment.json").read_text(encoding="utf-8"))
    assert result["scope"] == SCOPE
    records = {row["source"]: row for row in result["evidence"]}
    assert records["ga4"]["metrics"]["configured_goal_events"] == 0
    assert records["ga4"]["period"] == PERIOD
    assert records["crux"]["metrics"] == {} and records["crux"]["period"] is None
    assert records["crux"]["confidence"] == "coverage only"
    assert records["ga4"]["age_days"] == 0
    assert not any(action["source"] == "crux" for action in result["recommendations"])
    assert result["advertising_readiness"]["status"] == "requires_review"
    assert result["zero_spend_marketing"]
    assert any("conversion" in gap for gap in result["measurement_gaps"])
    assert all(action["developer_prompt"] for action in result["recommendations"])
    assess(store, SCOPE["tenant"], "other-app", NOW)
    empty = json.loads((store / "assessment.json").read_text(encoding="utf-8"))
    assert empty["evidence"] == []


def test_dedupe_delete_scope_and_retention(store):
    report, grant = ga4()
    fingerprint = stage(store, "one", report, grant)
    stage(store, "duplicate", report, grant)
    ingest(store, "one")
    with pytest.raises(ValueError, match="Duplicate"):
        ingest(store, "duplicate")
    assess(store, SCOPE["tenant"], SCOPE["application"], NOW)
    with pytest.raises(ValueError, match="No matching"):
        delete(store, "outside", SCOPE["application"], fingerprint, NOW)
    delete(store, SCOPE["tenant"], SCOPE["application"], fingerprint, NOW)
    assert not (store / "assessment.json").exists()
    with pytest.raises(ValueError, match="Duplicate"):
        ingest(store, "one")
    stage(store, "second", report | {"metrics": {"sessions": 13}}, grant)
    ingest(store, "second")
    assert purge(store, NOW + timedelta(days=1)) == 1
    assess(store, SCOPE["tenant"], SCOPE["application"], NOW + timedelta(days=1))
    assert '"evidence": []' in (store / "assessment.json").read_text(encoding="utf-8")


def test_authorization_rejects_hash_scope_expiry_and_links(store):
    report, grant = ga4()
    stage(store, "expired", report, grant | {"expires": NOW.isoformat()})
    stage(store, "different", report | {"scope": SCOPE | {"application": "other"}}, grant)
    stage(store, "production", report, grant | {"scope": SCOPE | {"environment": "production"}})
    stage(store, "changed", report, grant)
    write(store / "inbox" / "changed.json", report | {"metrics": {"sessions": 1}})
    for name in ("expired", "different", "production", "changed", "missing", "../outside"):
        with pytest.raises((ValueError, FileNotFoundError)):
            ingest(store, name)
    prospective = stage(store, "linked", report, grant)
    source = store / "inbox" / "linked.json"
    target = store / "outside.json"
    source.rename(target)
    try:
        source.symlink_to(target)
    except OSError:
        # A hardlink is rejected even when Windows disallows test symlink creation.
        source.hardlink_to(target)
    with pytest.raises(ValueError):
        ingest(store, "linked")
    assert prospective == sha256(target.read_bytes()).hexdigest()


def test_source_version_and_field_lab_contracts():
    search_binding = {"property": URL, "search_type": "web"}
    search = aggregate("search_console", search_binding, {"organic_clicks": 0})
    assert normalize(search, approval("search-console-aggregate-v1", search_binding, PERIOD,
                                     reporting_timezone="America/Toronto"), NOW)["metrics"] == {"organic_clicks": 0}
    ads_binding = {"customer_id": "1234567890", "campaign_id": "123"}
    ads = dict(schema_version=1, scope=SCOPE | ads_binding, currency="CAD", search_attempts=2,
               status="complete", completeness="aggregate_returned",
               period=dict(start=PERIOD[0], end=PERIOD[1], time_zone="America/Toronto", inclusive=True),
               provenance=dict(provider="Google Ads", method="GoogleAdsService.Search",
                               project_id="campaignrelay-ads-reporting", api_version="v26",
                               sdk_version="34.0.0", aggregation="one campaign, unsegmented",
                               retrieved_at_utc=SEEN),
               metrics=dict(clicks=0, conversions=0, cost_micros=0))
    result = normalize(ads, approval("stage-d-ads-v1", ads_binding, PERIOD, currency="CAD",
                                    reporting_timezone="America/Toronto"), NOW)
    assert result["metrics"] == {"ad_clicks": 0, "ads_conversions": 0, "ad_cost_micros": 0}
    local = dict(requestedUrl=URL, finalDisplayedUrl=URL, lighthouseVersion="13.0.0", fetchTime=SEEN,
                 configSettings={"formFactor": "mobile"}, categories={"performance": {"score": 0.9}},
                 audits={"robots-txt": {"score": 0}}, private_snippet="never copied")
    normalized = normalize(local, approval("lighthouse-json-v1", PAGE, DAY), NOW)
    assert normalized["source"] == "lighthouse" and normalized["findings"] == ["robots-txt"]
    assert "never copied" not in json.dumps(normalized)
    remote = dict(source="pagespeed_v5", kind="lab", url=URL, device="mobile", period=None, percentile=None,
                  version="13.6.0", coverage="partial", measured_at=SEEN, findings=[],
                  metrics={"lcp_ms": 2300}, scores={"performance": 0.95})
    assert normalize({"evidence": remote}, approval("pagespeed-normalized-v1", PAGE, DAY), NOW)[
        "metrics"
    ] == {"lab_lcp_ms": 2300, "lab_performance_score": 0.95}
    with pytest.raises(ValueError):
        normalize(search | {"schema_version": 2},
                  approval("search-console-aggregate-v1", search_binding, PERIOD), NOW)
