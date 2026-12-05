from fastapi.testclient import TestClient

from campaignrelay.app import app
from campaignrelay.workflow import build_report
from campaignrelay.providers import LiveGA4AnalyticsProvider, SimulatedAnalyticsProvider, select_analytics_provider

client = TestClient(app)


def test_provider_selection_defaults_to_simulation_and_exposes_live_adapter() -> None:
    assert isinstance(select_analytics_provider("fixture"), SimulatedAnalyticsProvider)
    assert isinstance(select_analytics_provider("live"), LiveGA4AnalyticsProvider)
    try:
        select_analytics_provider("unexpected")
    except ValueError as exc:
        assert "fixture or live" in str(exc)
    else:
        raise AssertionError("invalid provider mode must fail closed")


def test_brushbeats_separates_sources_and_is_synthetic() -> None:
    report = client.get("/api/workspaces/brushbeats/report").json()
    assert report["synthetic"] is True
    assert report["search_console"]["total_clicks"] == 24
    assert report["ga4"]["sessions"] == 240
    assert report["ads"]["attributed_conversions"] == 2
    assert report["ga4"]["event_evidence"][1]["enabled_ads_conversion"] is False
    assert report["ads"]["cost_per_observed_conversion_micros"] == 6_250_000
    assert report["search_console"]["query_coverage"] == "partial"


def test_unrelated_source_unconnected_and_stale() -> None:
    report = client.get("/api/workspaces/unrelated/report").json()
    assert report["search_console"]["state"] == "unconnected"
    assert report["ga4"]["state"] == "stale"
    assert report["ads"]["cost_per_observed_conversion_micros"] is None


def test_tenant_isolation_on_report_ids() -> None:
    assert client.get("/api/workspaces/unrelated/reports/synthetic-brushbeats-readiness-v1").status_code == 404
    assert client.get("/api/workspaces/brushbeats/reports/synthetic-brushbeats-readiness-v1").status_code == 200


def test_environment_and_property_mismatch_are_explicit() -> None:
    wrong_env = client.get("/api/workspaces/brushbeats/report?environment=production").json()
    assert wrong_env["ga4"]["state"] == "incompatible_scope"
    wrong_prop = client.get("/api/workspaces/brushbeats/report?property_ref=test-property-northstar").json()
    assert wrong_prop["ga4"]["state"] == "incompatible_scope"
    wrong_search_property = client.get("/api/workspaces/brushbeats/report?search_property=sc-domain:northstar.example").json()
    assert wrong_search_property["search_console"]["state"] == "incompatible_scope"


def test_query_dates_bounded_and_search_date_mismatch() -> None:
    assert client.get("/api/workspaces/brushbeats/report?start=2026-01-01&end=2026-11-28").status_code == 422
    report = client.get("/api/workspaces/brushbeats/report?start=2026-11-02&end=2026-11-29").json()
    assert report["search_console"]["comparison_state"] == "incompatible_date_range"


def test_search_console_site_binding_mismatch_is_unavailable() -> None:
    from copy import deepcopy
    from campaignrelay.workflow import _fixtures

    fixtures = deepcopy(_fixtures())
    fixtures["brushbeats"]["search_console"]["verified_site"] = "https://elsewhere.example"
    report = build_report("brushbeats", fixtures=fixtures)
    assert report["search_console"]["state"] == "incompatible_scope"


def test_missing_and_zero_conversions_have_unavailable_cost() -> None:
    fixtures = {"x": {"workspace_id": "x", "site": "https://x.example", "environment": "synthetic", "report_id": "x", "ga4": {"property_ref": "p", "connected": True, "freshness_hours": 1, "sessions": 0, "key_events": 0, "observed_events": [], "source_declared_events": [], "key_events_marked": [], "complete": True}, "ads": {"account_ref": "a", "connected": True, "currency": "CAD", "timezone": "UTC", "linked_property_ref": "p", "goal_events": [], "enabled_conversion_events": [], "spend_micros": 500, "complete": True}, "search_console": {"connected": False}, "mapping": {}}}
    for count in (0, None, "absent"):
        if count == "absent":
            fixtures["x"]["ads"].pop("attributed_conversions", None)
        else:
            fixtures["x"]["ads"]["attributed_conversions"] = count
        assert build_report("x", fixtures=fixtures)["ads"]["cost_per_observed_conversion_micros"] is None


def test_home_page_clearly_marks_synthetic() -> None:
    response = client.get("/")
    assert "SYNTHETIC FIXTURE" in response.text
    assert "Organic clicks" in response.text
    unrelated = client.get("/?workspace=unrelated")
    assert unrelated.status_code == 200
    assert "Search Console clicks: 0" in unrelated.text
