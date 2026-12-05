from base64 import b64encode
from datetime import datetime, timezone
from types import SimpleNamespace

import google.auth
import pytest
from fastapi.testclient import TestClient
from google.analytics.data_v1alpha import types as alpha
from google.analytics.data_v1beta import types as beta

from campaignrelay import analytics
from campaignrelay.app import app
from campaignrelay.live_ga4 import DEV_PROPERTY_ID, DEV_STREAM_ID, READ_SCOPE, LiveGA4Dev

BASE = "/api/analytics/brushbeats/development"
PASSWORD = "x" * 32
TOKEN = b64encode(f"brushbeats:{PASSWORD}".encode()).decode()


def row(dimensions: list[str], metrics: list[str]) -> dict:
    return {
        "dimension_values": [{"value": value} for value in dimensions],
        "metric_values": [{"value": value} for value in metrics],
    }


@pytest.fixture
def mocked_live(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_MODE", "live")
    monkeypatch.setenv("CAMPAIGNRELAY_LOCAL_ANALYTICS_PASSWORD", PASSWORD)
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", "dev-reader.example.invalid")
    monkeypatch.setattr(google.auth, "default", lambda **kwargs: ("mock ADC", None))
    state = SimpleNamespace(calls=[], credential_scopes=[], stream=DEV_STREAM_ID,
                            fail=False, fail_funnel=False, empty=False, limited=False)

    class Provider:
        def run_report(self, *, request: beta.RunReportRequest, timeout: int, **options: object) -> beta.RunReportResponse:
            state.calls.append(request)
            if state.fail:
                raise RuntimeError("private provider response")
            if state.empty:
                return beta.RunReportResponse()
            if len(request.metrics) == 4:
                return beta.RunReportResponse(rows=[row([state.stream], ["12", "15", "22", "34"])])
            return beta.RunReportResponse(
                rows=[
                    row([state.stream, "brushing_started"], ["12"]),
                    row([state.stream, "brushing_completed"], ["7"]),
                    row([state.stream, "video_progress"], ["0"]),
                    row([state.stream, "brushbeats.reminder:displayed"], ["2"]),
                ],
                metadata={"subject_to_thresholding": state.limited},
            )

        def run_funnel_report(self, *, request: alpha.RunFunnelReportRequest,
                              timeout: int, **options: object) -> alpha.RunFunnelReportResponse:
            state.calls.append(request)
            if state.fail_funnel:
                raise RuntimeError("funnel provider unavailable")
            if state.empty:
                return alpha.RunFunnelReportResponse()
            return alpha.RunFunnelReportResponse(funnel_table={
                "dimension_headers": [{"name": "funnelStepName"}],
                "metric_headers": [{"name": "activeUsers"}],
                "rows": [
                    row([f"{index}. {step.name}"], [str(10 - index)])
                    for index, step in enumerate(request.funnel.steps, 1)
                ],
            })

        def run_realtime_report(self, *, request: beta.RunRealtimeReportRequest, **options: object) -> beta.RunRealtimeReportResponse:
            state.calls.append(request)
            if len(request.metrics) == 3:
                return beta.RunRealtimeReportResponse(
                    rows=[row([state.stream], ["2", "4", "7"])],
                )
            return beta.RunRealtimeReportResponse(
                rows=[row(["flossing_completed", state.stream, "BrushBeats Dev Web"], ["3"])],
            )

    def impersonate(**kwargs: object) -> str:
        state.credential_scopes.append(kwargs["target_scopes"])
        return "mock scoped credential"

    adapter = LiveGA4Dev(
        client_factory=lambda **kwargs: Provider(),
        funnel_client_factory=lambda **kwargs: Provider(),
        credentials_factory=impersonate,
        clock=lambda: datetime(2026, 12, 5, 2, tzinfo=timezone.utc),
    )
    monkeypatch.setattr(analytics, "LiveGA4Dev", lambda: adapter)
    return state


def authenticated_client() -> TestClient:
    return TestClient(app, headers={"Authorization": f"Basic {TOKEN}"})


def test_authentication_and_scope_block_all_unauthorized_provider_calls(
    mocked_live: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    unauthenticated = TestClient(app)
    for route in ("/", "/analytics", f"{BASE}/connection", f"{BASE}/report", f"{BASE}/realtime",
                  "/api/workspaces/brushbeats/report", "/api/workspaces/brushbeats/brushing-activity",
                  "/api/workspaces/brushbeats/reports/live-brushbeats-dev-2026-12-04"):
        response = unauthenticated.get(route)
        assert response.status_code == 401
        assert response.headers["Cache-Control"] == "no-store"
    assert unauthenticated.get(f"{BASE}/report", headers={"Authorization": "Basic invalid"}).status_code == 401
    client = authenticated_client()
    for route in ("/api/analytics/other/development/report", "/api/analytics/brushbeats/production/report",
                  f"{BASE}/report?property_id=543948567", f"{BASE}/connection?stream_id=999",
                  f"{BASE}/realtime?property_id=543948567"):
        assert client.get(route).status_code == 403
    monkeypatch.delenv("CAMPAIGNRELAY_LOCAL_ANALYTICS_PASSWORD")
    assert client.get(f"{BASE}/report").status_code == 401
    assert mocked_live.calls == []


@pytest.mark.parametrize(("days", "first_day"), [(1, "2026-12-03"), (7, "2026-11-27"), (30, "2026-11-04")])
def test_window_metrics_goals_and_ordered_funnel(
    mocked_live: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, days: int, first_day: str,
) -> None:
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_GOALS", "video_progress,video_complete")
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_FUNNEL", "video_progress,video_complete")
    response = authenticated_client().get(f"{BASE}/report", params={"days": days})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    report = response.json()
    assert report["state"] == "LIVE GA4"
    assert report["fetched_at"] == "2026-12-05T02:00:00+00:00"
    assert report["window"] == {"start": first_day, "end": "2026-12-03", "days": days}
    assert report["metrics"] == {"activeUsers": 12, "sessions": 15, "screenPageViews": 22, "eventCount": 34}
    assert report["goals"] == [
        {"event": "video_progress", "count": 0, "status": "zero"},
        {"event": "video_complete", "count": None, "status": "not_observed"},
    ]
    assert [step["count"] for step in report["funnel"]] == [9, 8]
    assert report["completion_rate_percent"] == 88.9
    assert "processing" in report["freshness_warning"]
    assert len(mocked_live.calls) == 3
    for request in mocked_live.calls:
        assert request.property == f"properties/{DEV_PROPERTY_ID}"
        assert request.dimension_filter.filter.field_name == "streamId"
        assert request.dimension_filter.filter.string_filter.value == DEV_STREAM_ID
        assert request.date_ranges[0].start_date == first_day
    assert not mocked_live.calls[-1].funnel.is_open_funnel
    assert mocked_live.credential_scopes == [[READ_SCOPE], [READ_SCOPE]]


def test_disconnected_empty_and_partial_are_distinct(mocked_live: SimpleNamespace) -> None:
    client = authenticated_client()
    mocked_live.empty = True
    probe = client.get(f"{BASE}/connection").json()
    assert len(mocked_live.calls) == 1
    assert probe["state"] == "LIVE GA4" and probe["stream_evidence"] == "no_rows"
    assert "metrics" not in probe
    report = client.get(f"{BASE}/report").json()
    assert report["data_status"] == "no_rows" and report["metrics"] is None
    mocked_live.empty = False
    mocked_live.limited = True
    mocked_live.fail_funnel = True
    report = client.get(f"{BASE}/report").json()
    assert report["events"][-1]["status"] == "unavailable"
    assert report["funnel_status"] == "unavailable"
    assert report["completion_rate_percent"] is None
    assert report["metrics"]["activeUsers"] == 12
    mocked_live.fail = True
    response = client.get(f"{BASE}/report")
    assert response.json()["state"] == "DISCONNECTED"
    assert "metrics" not in response.json()
    assert "private provider response" not in response.text


def test_realtime_and_connection_reject_unexpected_stream(mocked_live: SimpleNamespace) -> None:
    client = authenticated_client()
    realtime = client.get(f"{BASE}/realtime").json()
    assert realtime["state"] == "LIVE GA4"
    assert realtime["metrics"] == {"activeUsers": 2, "screenPageViews": 4, "eventCount": 7}
    assert realtime["events"][3] == {"event": "flossing_completed", "count": 3, "status": "observed"}
    assert mocked_live.calls[0].dimension_filter.filter.string_filter.value == DEV_STREAM_ID
    mocked_live.stream = "999"
    for route in ("connection", "realtime", "report"):
        assert client.get(f"{BASE}/{route}").json()["state"] == "DISCONNECTED"


def test_fixture_remains_default_and_live_html_uses_selected_window(
    mocked_live: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    html = authenticated_client().get("/analytics?days=1")
    assert html.status_code == 200
    assert "2026-12-03 to 2026-12-03" in html.text
    assert "Funnel stages" in html.text
    assert authenticated_client().get("/analytics?days=13").status_code == 422
    monkeypatch.delenv("CAMPAIGNRELAY_GA4_MODE")
    count = len(mocked_live.calls)
    assert "DEMO DATA" in TestClient(app).get("/analytics").text
    assert TestClient(app).get(f"{BASE}/connection").json()["state"] == "DISCONNECTED"
    assert len(mocked_live.calls) == count


def test_today_and_realtime_preserve_exact_event_names(
    mocked_live: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_EXTRA_EVENTS", "brushbeats.reminder:displayed")
    client = authenticated_client()
    report = client.get(f"{BASE}/report?today=true").json()
    assert report["window"] == {"start": "2026-12-04", "end": "2026-12-04", "days": 1}
    assert report["partial_day"] is True
    assert report["fetched_at_toronto"] == "2026-12-04 21:00:00 EST"
    assert report["events"][-1] == {
        "event": "brushbeats.reminder:displayed", "count": 2, "status": "observed",
    }
    today = client.get("/analytics?view=today")
    assert "Today · partial-day data" in today.text and "America/Toronto" in today.text
    assert "brushbeats.reminder:displayed" in today.text
    realtime = client.get("/analytics?view=realtime")
    assert "Realtime · last 30 minutes" in realtime.text
    assert "Unavailable in Realtime" in realtime.text
    assert "flossing_completed" in realtime.text
    assert mocked_live.calls[-1].minute_ranges[0].start_minutes_ago == 29
    assert mocked_live.calls[-1].dimension_filter.filter.string_filter.value == DEV_STREAM_ID
