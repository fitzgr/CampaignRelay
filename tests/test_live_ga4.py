from base64 import b64encode
from datetime import date, datetime, timezone
from types import SimpleNamespace

import google.auth
from google.auth import compute_engine
import pytest
from fastapi.testclient import TestClient

import campaignrelay.app as app_module
from campaignrelay import live_ga4
from campaignrelay.live_ga4 import (
    DEV_PROPERTY_ID,
    DEV_STREAM_ID,
    DEV_STREAM_NAME,
    LiveGA4Error,
    LiveGA4Dev,
    build_live_report,
    build_brushing_activity_report,
)


def _row(event: str, count: int, stream: str = DEV_STREAM_NAME) -> SimpleNamespace:
    return SimpleNamespace(
        dimension_values=[SimpleNamespace(value=event), SimpleNamespace(value=stream)],
        metric_values=[SimpleNamespace(value=str(count))],
    )


def test_live_adapter_uses_readonly_scope_and_exact_dev_query(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", "dev-reader@example.iam.gserviceaccount.com")
    monkeypatch.setattr(google.auth, "default", lambda **kwargs: ("source ADC", None))
    captured: dict = {}

    def credentials_factory(**kwargs: object) -> str:
        captured["credentials"] = kwargs
        return "impersonated read-only credentials"

    class Client:
        def __init__(self, **kwargs: object) -> None:
            captured["client"] = kwargs

        def run_report(self, *, request: object, **options: object) -> SimpleNamespace:
            captured["request"] = request
            return SimpleNamespace(rows=[_row("brushing_started", 2), _row("brushing_completed", 99, "Wrong stream"), _row("other", 5)])

        def run_realtime_report(self, *, request: object, **options: object) -> SimpleNamespace:
            captured["realtime_request"] = request
            return SimpleNamespace(rows=[SimpleNamespace(
                dimension_values=[SimpleNamespace(value="brushing_started"),
                                  SimpleNamespace(value=DEV_STREAM_ID),
                                  SimpleNamespace(value=DEV_STREAM_NAME)],
                metric_values=[SimpleNamespace(value="3")],
            )], row_count=1)

    adapter = LiveGA4Dev(
        client_factory=Client,
        credentials_factory=credentials_factory,
        clock=lambda: datetime(2026, 12, 4, 14, 30, tzinfo=timezone.utc),
    )
    result = adapter.fetch()
    request = captured["request"]
    assert request.property == f"properties/{DEV_PROPERTY_ID}"
    assert [(x.start_date, x.end_date) for x in request.date_ranges] == [("2026-12-04", "2026-12-04")]
    assert [x.name for x in request.dimensions] == ["eventName", "streamName"]
    assert [x.name for x in request.metrics] == ["eventCount"]
    assert captured["credentials"]["target_scopes"] == ["https://www.googleapis.com/auth/analytics.readonly"]
    assert result["fetched_at"] == "2026-12-04T14:30:00Z"
    assert result["events"] == [
        {"event_name": "brushing_started", "row_returned": True, "event_count": 2},
        {"event_name": "other", "row_returned": True, "event_count": 5},
    ]
    assert result["tracked_events"] == [
        {"event_name": "brushing_started", "row_returned": True, "event_count": 2},
        {"event_name": "brushing_completed", "row_returned": False, "event_count": None},
        {"event_name": "flossing_started", "row_returned": False, "event_count": None},
        {"event_name": "flossing_completed", "row_returned": False, "event_count": None},
    ]
    realtime = adapter.fetch_realtime()
    realtime_request = captured["realtime_request"]
    assert [x.name for x in realtime_request.dimensions] == ["eventName", "streamId", "streamName"]
    assert [x.name for x in realtime_request.metrics] == ["eventCount"]
    assert [(x.start_minutes_ago, x.end_minutes_ago) for x in realtime_request.minute_ranges] == [(29, 0)]
    assert realtime_request.dimension_filter.filter.field_name == "streamId"
    assert realtime_request.dimension_filter.filter.string_filter.value == DEV_STREAM_ID
    assert realtime["events"] == [{
        "event_name": "brushing_started", "stream_id": DEV_STREAM_ID,
        "stream_name": DEV_STREAM_NAME, "event_count": 3,
    }]
    assert realtime["featured_events"][0] == {
        "event_name": "brushing_started", "row_returned": True, "event_count": 3,
    }
    assert realtime["featured_events"][1]["row_returned"] is False


def test_live_adapter_rejects_production_and_other_dates() -> None:
    adapter = LiveGA4Dev()
    with pytest.raises(ValueError, match="restricted"):
        adapter.fetch(property_id="543948567")
    with pytest.raises(ValueError, match="restricted"):
        adapter.fetch(start_date=datetime(2026, 12, 3).date())


def test_live_report_authentication_failure_has_no_fixture_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", raising=False)
    report = build_live_report(workspace="brushbeats")
    assert report["ga4"]["state"] == "authentication_error"
    assert report["ga4"]["error_class"] == "MissingImpersonationTarget"
    assert report["ga4"]["events"] == []
    assert "sessions" not in report["ga4"]


def test_live_report_api_failure_is_not_replaced_with_fixture_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", "reader@example.iam.gserviceaccount.com")
    monkeypatch.setattr(google.auth, "default", lambda **kwargs: ("ADC", None))

    class FailingClient:
        def __init__(self, **kwargs: object) -> None:
            pass

        def run_report(self, *, request: object, **options: object) -> None:
            raise RuntimeError("private provider response must not be logged")

    adapter = LiveGA4Dev(client_factory=FailingClient, credentials_factory=lambda **kwargs: "readonly")
    report = build_live_report(workspace="brushbeats", adapter=adapter)
    assert report["ga4"]["state"] == "api_error"
    assert report["ga4"]["error_class"] == "RuntimeError"
    assert "sessions" not in report["ga4"]


def test_realtime_failure_does_not_replace_successful_daily_report() -> None:
    class RealtimeFailingAdapter:
        def fetch(self, **kwargs: object) -> dict:
            return {"state": "ready", "source": "Live GA4", "events": [], "fetched_at": "now"}

        def fetch_realtime(self, **kwargs: object) -> dict:
            raise LiveGA4Error("api_error", "ServiceUnavailable")

    report = build_live_report(workspace="brushbeats", adapter=RealtimeFailingAdapter())  # type: ignore[arg-type]
    assert report["ga4"]["state"] == "ready"
    assert report["realtime"]["state"] == "api_error"
    assert report["realtime"]["error_class"] == "ServiceUnavailable"
    assert "sessions" not in report["ga4"]


def test_historical_brushing_query_uses_exact_dates_stream_filter_and_missing_states(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", "dev-reader@example.iam.gserviceaccount.com")
    monkeypatch.setattr(google.auth, "default", lambda **kwargs: ("source ADC", None))
    captured: dict = {}

    def row(day: str, name: str, count: str) -> SimpleNamespace:
        return SimpleNamespace(
            dimension_values=[SimpleNamespace(value=day), SimpleNamespace(value=name)],
            metric_values=[SimpleNamespace(value=count)],
        )

    class Client:
        def __init__(self, **kwargs: object) -> None:
            pass

        def run_report(self, *, request: object, **options: object) -> SimpleNamespace:
            captured["request"] = request
            return SimpleNamespace(rows=[
                row("20261104", "brushing_started", "0"),
                row("20261104", "brushing_reset", "2"),
                row("20261106", "brushing_completed", "1"),
                row("20261104", "page_view", "4"),
            ], row_count=4)

    report = build_brushing_activity_report(
        workspace="brushbeats", start_date=date(2026, 11, 4), end_date=date(2026, 12, 3),
        adapter=LiveGA4Dev(client_factory=Client, credentials_factory=lambda **kwargs: "readonly"),
    )
    request = captured["request"]
    assert request.property == "properties/567114852"
    assert [(item.start_date, item.end_date) for item in request.date_ranges] == [("2026-11-04", "2026-12-03")]
    assert [item.name for item in request.dimensions] == ["date", "eventName"]
    assert [item.name for item in request.metrics] == ["eventCount"]
    assert request.dimension_filter.filter.field_name == "streamId"
    assert request.dimension_filter.filter.string_filter.value == DEV_STREAM_ID
    assert report["ga4"]["events"] == [
        {"event_name": "brushing_completed", "row_returned": True, "event_count": 1},
        {"event_name": "brushing_reset", "row_returned": True, "event_count": 2},
        {"event_name": "brushing_started", "row_returned": True, "event_count": 0},
    ]
    first_day, second_day, third_day = report["ga4"]["daily_rows"][:3]
    assert first_day["starts"] == {"row_returned": True, "event_count": 0}
    assert first_day["completions"] == {"row_returned": False, "event_count": None}
    assert first_day["no_brushing_rows"] is False
    assert second_day["no_brushing_rows"] is True
    assert third_day["completions"] == {"row_returned": True, "event_count": 1}
    assert len(report["ga4"]["daily_rows"]) == 30


def test_live_report_rejects_unrelated_workspace_and_production_property() -> None:
    with pytest.raises(ValueError, match="development workspace"):
        build_live_report(workspace="unrelated")
    with pytest.raises(ValueError, match="production is rejected"):
        build_live_report(workspace="brushbeats", property_id="543948567")


def test_live_mode_uses_live_report_for_json_and_html_and_rejects_scope_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_MODE", "live")
    monkeypatch.setenv("CAMPAIGNRELAY_LOCAL_ANALYTICS_PASSWORD", "x" * 32)
    report = {
        "report_id": "live-brushbeats-dev-2026-12-04",
        "workspace": "BrushBeats Dev",
        "site": "https://dev.brushbeats.ca",
        "environment": "development",
        "mode": "live_ga4",
        "synthetic": False,
        "window": {"start": "2026-12-04", "end": "2026-12-04"},
        "ga4": {
            "state": "ready", "source": "Live GA4", "property_id": DEV_PROPERTY_ID,
            "property_name": "BrushBeats Dev", "stream_name": DEV_STREAM_NAME,
            "measurement_id": "G-GH6EXCTYL4", "fetched_at": "2026-12-04T14:30:00Z",
            "events": [{"event_name": "page_view", "row_returned": True, "event_count": 4}],
            "tracked_events": [{"event_name": "brushing_started", "row_returned": False, "event_count": None}],
        },
    }
    class FakeAdapter:
        def fetch(self, **kwargs: object) -> dict:
            return report["ga4"]

        def fetch_realtime(self, **kwargs: object) -> dict:
            return {"state": "empty_stream", "events": [], "featured_events": [],
                    "source": "Live GA4 Realtime", "fetched_at": "2026-12-04T09:30:00-05:00",
                    "property_name": "BrushBeats Dev", "stream_name": DEV_STREAM_NAME,
                    "stream_id": DEV_STREAM_ID, "measurement_id": "G-GH6EXCTYL4",
                    "window": {"start_minutes_ago": 29, "end_minutes_ago": 0,
                               "label": "Last 30 minutes"}}

    monkeypatch.setattr("campaignrelay.live_ga4.LiveGA4Dev", lambda: FakeAdapter())
    token = b64encode(("brushbeats:" + "x" * 32).encode()).decode()
    client = TestClient(app_module.app, headers={"Authorization": f"Basic {token}"})
    response = client.get("/api/workspaces/brushbeats/report")
    assert response.status_code == 200
    assert response.json()["ga4"]["source"] == "Live GA4"
    assert response.json()["realtime"]["state"] == "empty_stream"
    assert response.json()["synthetic"] is False
    assert "sessions" not in response.json()["ga4"]
    assert "Live GA4" in client.get("/").text
    assert "GA4 Realtime · Last 30 minutes" in client.get("/").text
    assert "Daily event count" in client.get("/").text
    assert "page_view" in client.get("/").text
    assert client.get("/api/workspaces/brushbeats/report?property_ref=543948567").status_code == 422
    assert client.get("/api/workspaces/unrelated/report").status_code == 422
    assert client.get("/api/workspaces/brushbeats/report?start=2026-12-03").status_code == 422
    assert client.get("/api/workspaces/brushbeats/reports/live-brushbeats-dev-2026-12-04").status_code == 200


def test_historical_brushing_api_and_page_use_live_report(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_MODE", "live")
    monkeypatch.setenv("CAMPAIGNRELAY_LOCAL_ANALYTICS_PASSWORD", "x" * 32)
    captured: dict = {}

    def fake_report(*, workspace: str, start_date: date, end_date: date) -> dict:
        captured.update(workspace=workspace, start=start_date.isoformat(), end=end_date.isoformat())
        return {
            "report_id": "test", "mode": "live_ga4_brushing_activity", "synthetic": False,
            "ga4": {"state": "ready", "property_name": "BrushBeats Dev", "property_id": DEV_PROPERTY_ID,
                    "stream_name": DEV_STREAM_NAME, "stream_id": DEV_STREAM_ID,
                    "measurement_id": "G-GH6EXCTYL4", "date_range": {"start": captured["start"],
                    "end": captured["end"]}, "fetched_at": "2026-12-04T10:00:00-05:00",
                    "events": [{"event_name": "brushing_reset", "event_count": 4}],
                    "daily_rows": [{"date": "2026-11-04", "starts": {"row_returned": False,
                    "event_count": None}, "completions": {"row_returned": False, "event_count": None},
                    "no_brushing_rows": True}]},
        }

    monkeypatch.setattr(app_module, "build_brushing_activity_report", fake_report)
    token = b64encode(("brushbeats:" + "x" * 32).encode()).decode()
    client = TestClient(app_module.app, headers={"Authorization": f"Basic {token}"})
    url = "/api/workspaces/brushbeats/brushing-activity?start=2026-11-04&end=2026-12-03"
    response = client.get(url)
    assert response.status_code == 200
    assert response.json()["ga4"]["events"][0]["event_name"] == "brushing_reset"
    assert response.json()["ga4"]["date_range"] == {"start": "2026-11-04", "end": "2026-12-03"}
    page = client.get("/?activity=brushing&start=2026-11-04&end=2026-12-03")
    assert page.status_code == 200
    assert "No row returned" in page.text
    assert "No brushing_* rows returned" in page.text
    assert "2026-11-04 through 2026-12-03" in page.text
    assert captured == {"workspace": "brushbeats", "start": "2026-11-04", "end": "2026-12-03"}
def test_hosted_credentials_require_verified_metadata_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("K_SERVICE", live_ga4.LIVE_PROJECT)
    monkeypatch.setenv("CAMPAIGNRELAY_RUNTIME", "pilot")
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_RUNTIME_IDENTITY", live_ga4.LIVE_RUNTIME_IDENTITY)
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", live_ga4.LIVE_READER_IDENTITY)
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_QUOTA_PROJECT", live_ga4.LIVE_PROJECT)
    source = compute_engine.Credentials()
    monkeypatch.setattr(google.auth, "default", lambda **kwargs: (source, live_ga4.LIVE_PROJECT))
    monkeypatch.setattr(live_ga4, "_runtime_identity", lambda: live_ga4.LIVE_RUNTIME_IDENTITY)
    minted = []
    adapter = LiveGA4Dev(credentials_factory=lambda **kwargs: minted.append(kwargs))
    adapter._credentials()
    assert minted == [{
        "source_credentials": source,
        "target_principal": live_ga4.LIVE_READER_IDENTITY,
        "target_scopes": [live_ga4.READ_SCOPE],
        "lifetime": 900,
        "quota_project_id": live_ga4.LIVE_PROJECT,
    }]
    monkeypatch.setattr(live_ga4, "_runtime_identity", lambda: "fixture@example.invalid")
    with pytest.raises(LiveGA4Error, match="UnexpectedRuntimeIdentity"):
        adapter._credentials()
    monkeypatch.setattr(google.auth, "default", lambda **kwargs: ("local-user", live_ga4.LIVE_PROJECT))
    with pytest.raises(LiveGA4Error, match="UnexpectedRuntimeIdentity"):
        adapter._credentials()
    for name in ("CAMPAIGNRELAY_GA4_QUOTA_PROJECT", "CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT",
                 "GOOGLE_APPLICATION_CREDENTIALS", "GCE_METADATA_HOST"):
        with monkeypatch.context() as patch:
            patch.setenv(name, "unapproved")
            with pytest.raises(LiveGA4Error, match="InvalidHostedCredentialsConfiguration"):
                adapter._credentials()
    assert len(minted) == 1
