"""Opt-in, read-only GA4 Data API adapter for the BrushBeats dev property."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import os
from typing import Any, Callable
from urllib.request import ProxyHandler, Request, build_opener
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import google.auth
from google.auth import compute_engine, impersonated_credentials
from google.auth.exceptions import DefaultCredentialsError, RefreshError
from google.api_core.exceptions import Unauthenticated
from google.analytics.data import BetaAnalyticsDataClient
from google.analytics.data_v1alpha import AlphaAnalyticsDataClient
from google.analytics.data_v1alpha import types as alpha
from google.analytics.data_v1beta.types import (
    BatchRunReportsRequest, DateRange, Dimension, Filter, FilterExpression, FilterExpressionList,
    MinuteRange, Metric,
    RunRealtimeReportRequest, RunReportRequest,
)

from campaignrelay.operational import report_rpc

DEV_PROPERTY_ID = "567114852"
PRODUCTION_PROPERTY_ID = "543948567"
DEV_PROPERTY_NAME = "BrushBeats Dev"
DEV_STREAM_NAME = "BrushBeats Dev Web"
DEV_MEASUREMENT_ID = "G-GH6EXCTYL4"
DEV_STREAM_ID = "16472964422"
DEV_SITE = "https://dev.brushbeats.ca"
REPORT_DATE = date(2026, 12, 4)
SOURCE_SCOPE = "https://www.googleapis.com/auth/cloud-platform"
READ_SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
LIVE_PROJECT = "campaignrelay-dev-pilot"
LIVE_RUNTIME_IDENTITY = f"campaignrelay-live@{LIVE_PROJECT}.iam.gserviceaccount.com"
LIVE_READER_IDENTITY = f"campaignrelay-ga4-reader@{LIVE_PROJECT}.iam.gserviceaccount.com"
HOSTED_TOKEN_LIFETIME = 900
EVENT_NAMES = (
    "brushing_started", "brushing_completed", "flossing_started", "flossing_completed",
)
REALTIME_FEATURE_PREFIXES = ("brushing_", "flossing_")
REALTIME_EXPECTED_EVENTS = (
    "brushing_started", "brushing_completed", "flossing_started", "flossing_completed",
)


def _toronto_time(value: datetime) -> datetime:
    try:
        return value.astimezone(ZoneInfo("America/Toronto"))
    except ZoneInfoNotFoundError:
        # Windows uses its configured local zone when system IANA data is absent.
        return value.astimezone()


class LiveGA4Error(Exception):
    """Sanitized live-read failure with an explicit category."""

    def __init__(self, state: str, error_class: str) -> None:
        super().__init__(error_class)
        self.state = state
        self.error_class = error_class


def _stream_filter(stream_id: str) -> FilterExpression:
    return FilterExpression(filter=Filter(
        field_name="streamId",
        string_filter=Filter.StringFilter(
            match_type=Filter.StringFilter.MatchType.EXACT, value=stream_id,
        ),
    ))


def validate_hosted_credentials_config() -> None:
    expected = {
        "K_SERVICE": LIVE_PROJECT,
        "CAMPAIGNRELAY_GA4_RUNTIME_IDENTITY": LIVE_RUNTIME_IDENTITY,
        "CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT": LIVE_READER_IDENTITY,
        "CAMPAIGNRELAY_GA4_QUOTA_PROJECT": LIVE_PROJECT,
    }
    overrides = ("GOOGLE_APPLICATION_CREDENTIALS", "GOOGLE_CLOUD_QUOTA_PROJECT",
                 "GCE_METADATA_HOST", "GCE_METADATA_IP", "GCE_METADATA_ROOT")
    if any(os.getenv(key) != value for key, value in expected.items()) or any(
        os.getenv(key) for key in overrides
    ):
        raise LiveGA4Error("authentication_error", "InvalidHostedCredentialsConfiguration")


def _runtime_identity() -> str:
    request = Request(
        "http://169.254.169.254/computeMetadata/v1/instance/service-accounts/default/email",
        headers={"Metadata-Flavor": "Google"},
    )
    with build_opener(ProxyHandler({})).open(request, timeout=2) as response:
        if response.headers.get("Metadata-Flavor") != "Google":
            raise LiveGA4Error("authentication_error", "InvalidRuntimeMetadata")
        payload = response.read(256)
        if not isinstance(payload, bytes):
            raise LiveGA4Error("authentication_error", "InvalidRuntimeMetadata")
        return payload.decode("ascii").strip()


class LiveGA4Dev:
    def __init__(self, *, client_factory: Callable[..., Any] | None = None,
                 credentials_factory: Callable[..., Any] | None = None,
                 funnel_client_factory: Callable[..., Any] | None = None,
                 clock: Callable[[], datetime] | None = None) -> None:
        self._client_factory = client_factory or BetaAnalyticsDataClient
        self._funnel_client_factory = funnel_client_factory or AlphaAnalyticsDataClient
        self._credentials_factory = credentials_factory or impersonated_credentials.Credentials
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _credentials(self) -> Any:
        hosted = os.getenv("CAMPAIGNRELAY_RUNTIME") == "pilot" or bool(os.getenv("K_SERVICE"))
        if hosted:
            validate_hosted_credentials_config()
        target = os.getenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", "").strip()
        if not target:
            raise LiveGA4Error("authentication_error", "MissingImpersonationTarget")
        source, project = google.auth.default(scopes=[SOURCE_SCOPE])
        if hosted:
            if (
                not isinstance(source, compute_engine.Credentials)
                or project != LIVE_PROJECT
                or _runtime_identity() != LIVE_RUNTIME_IDENTITY
            ):
                raise LiveGA4Error("authentication_error", "UnexpectedRuntimeIdentity")
            return self._credentials_factory(
                source_credentials=source, target_principal=target, target_scopes=[READ_SCOPE],
                lifetime=HOSTED_TOKEN_LIFETIME, quota_project_id=LIVE_PROJECT,
            )
        return self._credentials_factory(
            source_credentials=source, target_principal=target,
            target_scopes=[READ_SCOPE], lifetime=3600,
        )

    def _client(self) -> Any:
        return self._client_factory(credentials=self._credentials())

    def fetch_funnel(self, *, start: str, end: str, steps: tuple[str, ...],
                     rpc_timeout: float = 10) -> dict[str, int]:
        """Run a closed funnel of ordered GA4 events scoped to the same web stream."""
        stream_filter = alpha.FilterExpression(filter=alpha.Filter(
            field_name="streamId",
            string_filter=alpha.StringFilter(
                match_type=alpha.StringFilter.MatchType.EXACT, value=DEV_STREAM_ID,
            ),
        ))
        try:
            client = self._funnel_client_factory(credentials=self._credentials())
            response = report_rpc(client.run_funnel_report, alpha.RunFunnelReportRequest(
                property=f"properties/{DEV_PROPERTY_ID}",
                date_ranges=[alpha.DateRange(start_date=start, end_date=end)],
                dimension_filter=stream_filter,
                funnel=alpha.Funnel(is_open_funnel=False, steps=[
                    alpha.FunnelStep(
                        name=event,
                        filter_expression=alpha.FunnelFilterExpression(
                            funnel_event_filter=alpha.FunnelEventFilter(event_name=event),
                        ),
                    ) for event in steps
                ]),
            ), operation="funnel", timeout=rpc_timeout)
            table = response.funnel_table
            if not table.rows:
                return {}
            step_column = [header.name for header in table.dimension_headers].index("funnelStepName")
            user_column = [header.name for header in table.metric_headers].index("activeUsers")
            values = {
                row.dimension_values[step_column].value: int(row.metric_values[user_column].value)
                for row in table.rows
            }
            return {
                event: values[label] for index, event in enumerate(steps, 1)
                if (label := f"{index}. {event}") in values
            }
        except LiveGA4Error:
            raise
        except (DefaultCredentialsError, RefreshError, Unauthenticated) as exc:
            raise LiveGA4Error("authentication_error", type(exc).__name__) from None
        except Exception as exc:
            raise LiveGA4Error("api_error", type(exc).__name__) from None

    def fetch_dashboard(self, *, days: int, property_id: str, stream_id: str,
                        connection_only: bool = False, today: bool = False, previous: bool = False,
                        rpc_timeout: float = 10) -> dict[str, Any]:
        if (property_id, stream_id) != (DEV_PROPERTY_ID, DEV_STREAM_ID):
            raise ValueError("Only the authorized BrushBeats development property and stream are allowed")
        if days not in (1, 7, 30) or (today and (days != 1 or previous)):
            raise ValueError("Reporting window must be 1, 7 or 30 days")

        fetched_at = self._clock().astimezone(timezone.utc)
        end = fetched_at.astimezone(ZoneInfo("America/Toronto")).date()
        if not today:
            end -= timedelta(days=1 + (days if previous else 0))
        start = end - timedelta(days=days - 1)
        date_range = DateRange(start_date=start.isoformat(), end_date=end.isoformat())
        stream_filter = _stream_filter(stream_id)
        metric_names = ("activeUsers", "sessions", "screenPageViews", "eventCount")
        try:
            client = self._client()
            totals = report_rpc(client.run_report, RunReportRequest(
                property=f"properties/{property_id}", date_ranges=[date_range],
                dimensions=[Dimension(name="streamId")],
                metrics=[Metric(name=name) for name in metric_names],
                dimension_filter=stream_filter, keep_empty_rows=True, limit=2,
            ), operation="previous_totals" if previous else "current_totals", timeout=rpc_timeout)
            rows = list(totals.rows)
            if len(rows) > 1 or any(row.dimension_values[0].value != stream_id for row in rows):
                raise LiveGA4Error("api_error", "UnexpectedStream")
            metrics = ({
                name: int(value.value)
                for name, value in zip(metric_names, rows[0].metric_values, strict=True)
            } if rows else None)
            result: dict[str, Any] = {
                "fetched_at": fetched_at.isoformat(),
                "window": {"start": start.isoformat(), "end": end.isoformat(), "days": days},
                "partial_day": today,
                "stream_evidence": "observed" if rows else "no_rows",
                "metrics": metrics,
            }
            if connection_only:
                return {key: value for key, value in result.items() if key != "metrics"}

            events = report_rpc(client.run_report, RunReportRequest(
                property=f"properties/{property_id}", date_ranges=[date_range],
                dimensions=[Dimension(name="streamId"), Dimension(name="eventName")],
                metrics=[Metric(name="eventCount")], dimension_filter=stream_filter,
                keep_empty_rows=True, limit=10000,
            ), operation="previous_events" if previous else "current_events", timeout=rpc_timeout)
            counts: dict[str, int] = {}
            for row in events.rows:
                if row.dimension_values[0].value != stream_id:
                    raise LiveGA4Error("api_error", "UnexpectedStream")
                counts[row.dimension_values[1].value] = int(row.metric_values[0].value)
            metadata = events.metadata
            result["event_coverage_limited"] = bool(
                metadata.subject_to_thresholding or metadata.data_loss_from_other_row
                or events.row_count > len(events.rows)
            )
            result["counts"] = counts
            return result
        except LiveGA4Error:
            raise
        except (DefaultCredentialsError, RefreshError, Unauthenticated) as exc:
            raise LiveGA4Error("authentication_error", type(exc).__name__) from None
        except Exception as exc:
            raise LiveGA4Error("api_error", type(exc).__name__) from None

    def fetch_growth_segments(
        self, *, start: date, end: date, features: tuple[str, ...], rpc_timeout: float = 5,
    ) -> dict[str, dict[str, int]]:
        """Return supported aggregate segments for the fixed DEV binding."""
        if not 0 <= (end - start).days < 30 or not features or len(features) > 10:
            raise ValueError("Invalid growth segment request")
        stream = _stream_filter(DEV_STREAM_ID)
        feature_filter = FilterExpression(and_group=FilterExpressionList(expressions=[
            stream, FilterExpression(filter=Filter(
                field_name="eventName", in_list_filter=Filter.InListFilter(values=features, case_sensitive=True),
            )),
        ]))
        kinds = ("channels", "audience", "features")
        dimensions = ("sessionDefaultChannelGroup", "newVsReturning", "eventName")
        try:
            response = report_rpc(self._client().batch_run_reports, BatchRunReportsRequest(
                property=f"properties/{DEV_PROPERTY_ID}",
                requests=[
                    RunReportRequest(
                        date_ranges=[DateRange(start_date=start.isoformat(), end_date=end.isoformat())],
                        dimensions=[Dimension(name="streamId"), Dimension(name=dimension)],
                        metrics=[Metric(name="activeUsers")], dimension_filter=scope, limit=100,
                    )
                    for dimension, scope in zip(dimensions, (stream, stream, feature_filter), strict=True)
                ],
            ), operation="segments", timeout=rpc_timeout)
            result: dict[str, dict[str, int]] = {}
            for kind, report in zip(kinds, response.reports, strict=True):
                if any(row.dimension_values[0].value != DEV_STREAM_ID for row in report.rows):
                    raise LiveGA4Error("api_error", "UnexpectedStream")
                if (report.metadata.subject_to_thresholding or report.metadata.data_loss_from_other_row
                        or report.row_count > len(report.rows)):
                    continue
                result[kind] = {
                    row.dimension_values[1].value: int(row.metric_values[0].value)
                    for row in report.rows
                    if row.dimension_values[1].value != "(not set)"
                    and (kind != "features" or row.dimension_values[1].value in features)
                }
            if "audience" in result:
                segments = result["audience"]
                result["audience"] = {key.title(): segments[key] for key in ("new", "returning") if key in segments}
            return result
        except LiveGA4Error:
            raise
        except Exception as exc:
            raise LiveGA4Error("api_error", type(exc).__name__) from None

    def fetch(self, *, property_id: str = DEV_PROPERTY_ID, start_date: date = REPORT_DATE,
              end_date: date = REPORT_DATE) -> dict[str, Any]:
        if property_id == PRODUCTION_PROPERTY_ID or property_id != DEV_PROPERTY_ID:
            raise ValueError("Live GA4 is restricted to the BrushBeats Dev property")
        if start_date != REPORT_DATE or end_date != REPORT_DATE:
            raise ValueError("This live report is restricted to 2026-12-04")

        fetched_at = self._clock().astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        try:
            client = self._client()
            request = RunReportRequest(
                property=f"properties/{DEV_PROPERTY_ID}",
                date_ranges=[DateRange(start_date=REPORT_DATE.isoformat(), end_date=REPORT_DATE.isoformat())],
                dimensions=[Dimension(name="eventName"), Dimension(name="streamName")],
                metrics=[Metric(name="eventCount")],
                dimension_filter=_stream_filter(DEV_STREAM_ID),
                limit=10000,
            )
            response = client.run_report(request=request, timeout=10, retry=None)
        except LiveGA4Error:
            raise
        except (DefaultCredentialsError, RefreshError, Unauthenticated) as exc:
            raise LiveGA4Error("authentication_error", type(exc).__name__) from None
        except Exception as exc:
            raise LiveGA4Error("api_error", type(exc).__name__) from None

        try:
            counts: dict[str, int] = {}
            for row in response.rows:
                event_name = row.dimension_values[0].value
                stream_name = row.dimension_values[1].value
                if stream_name != DEV_STREAM_NAME:
                    continue
                counts[event_name] = int(row.metric_values[0].value)
        except (AttributeError, IndexError, TypeError, ValueError) as exc:
            raise LiveGA4Error("api_error", f"MalformedResponse:{type(exc).__name__}") from None

        return {
            "state": "ready",
            "source": "Live GA4",
            "property_id": DEV_PROPERTY_ID,
            "property_name": DEV_PROPERTY_NAME,
            "stream_name": DEV_STREAM_NAME,
            "stream_id": DEV_STREAM_ID,
            "measurement_id": DEV_MEASUREMENT_ID,
            "site": DEV_SITE,
            "time_zone": "America/Toronto",
            "date_range": {"start": REPORT_DATE.isoformat(), "end": REPORT_DATE.isoformat()},
            "fetched_at": fetched_at,
            "dimensions": ["eventName", "streamName", "eventCount"],
            "events": [
                {"event_name": name, "row_returned": True, "event_count": count}
                for name, count in sorted(counts.items())
            ],
            "tracked_events": [
                {"event_name": name, "row_returned": name in counts,
                 "event_count": counts.get(name)}
                for name in EVENT_NAMES
            ],
            "row_count": getattr(response, "row_count", None),
            "stream_grouped": True,
        }

    def fetch_realtime(self, *, property_id: str = DEV_PROPERTY_ID,
                       stream_id: str = DEV_STREAM_ID,
                       include_totals: bool = False) -> dict[str, Any]:
        if property_id == PRODUCTION_PROPERTY_ID or property_id != DEV_PROPERTY_ID:
            raise ValueError("Live GA4 is restricted to the BrushBeats Dev property")
        if stream_id != DEV_STREAM_ID:
            raise ValueError("Realtime GA4 is restricted to the verified BrushBeats Dev Web stream")

        try:
            client = self._client()
            request = RunRealtimeReportRequest(
                property=f"properties/{DEV_PROPERTY_ID}",
                dimensions=[
                    Dimension(name="eventName"), Dimension(name="streamId"),
                    Dimension(name="streamName"),
                ],
                metrics=[Metric(name="eventCount")],
                minute_ranges=[MinuteRange(start_minutes_ago=29, end_minutes_ago=0)],
                dimension_filter=_stream_filter(stream_id),
                limit=10000,
            )
            response = client.run_realtime_report(request=request, timeout=10, retry=None)
            metrics = None
            if include_totals:
                metric_names = ("activeUsers", "screenPageViews", "eventCount")
                totals = client.run_realtime_report(request=RunRealtimeReportRequest(
                    property=f"properties/{DEV_PROPERTY_ID}",
                    dimensions=[Dimension(name="streamId")],
                    metrics=[Metric(name=name) for name in metric_names],
                    minute_ranges=request.minute_ranges, dimension_filter=_stream_filter(stream_id),
                    limit=2,
                ), timeout=10, retry=None)
                rows = list(totals.rows)
                if len(rows) > 1 or any(row.dimension_values[0].value != stream_id for row in rows):
                    raise LiveGA4Error("api_error", "UnexpectedStream")
                if rows:
                    metrics = dict(zip(metric_names, (
                        int(value.value) for value in rows[0].metric_values
                    ), strict=True))
        except LiveGA4Error:
            raise
        except (DefaultCredentialsError, RefreshError, Unauthenticated) as exc:
            raise LiveGA4Error("authentication_error", type(exc).__name__) from None
        except Exception as exc:
            raise LiveGA4Error("api_error", type(exc).__name__) from None

        try:
            events: list[dict[str, Any]] = []
            for row in response.rows:
                if row.dimension_values[1].value != stream_id:
                    raise LiveGA4Error("api_error", "UnexpectedStream")
                events.append({
                    "event_name": row.dimension_values[0].value,
                    "stream_id": row.dimension_values[1].value,
                    "stream_name": row.dimension_values[2].value,
                    "event_count": int(row.metric_values[0].value),
                })
        except (AttributeError, IndexError, TypeError, ValueError) as exc:
            raise LiveGA4Error("api_error", f"MalformedResponse:{type(exc).__name__}") from None

        fetched_at = _toronto_time(self._clock()).isoformat()
        return {
            "state": "ready" if events else "empty_stream",
            "source": "Live GA4 Realtime",
            "property_id": DEV_PROPERTY_ID,
            "property_name": DEV_PROPERTY_NAME,
            "stream_id": DEV_STREAM_ID,
            "stream_name": DEV_STREAM_NAME,
            "measurement_id": DEV_MEASUREMENT_ID,
            "time_zone": "America/Toronto",
            "window": {"start_minutes_ago": 29, "end_minutes_ago": 0,
                       "label": "Last 30 minutes"},
            "fetched_at": fetched_at,
            "metrics": metrics,
            "dimensions": ["eventName", "streamId", "streamName", "eventCount"],
            "events": events,
            "featured_events": [
                {"event_name": name, "row_returned": True, "event_count": event["event_count"]}
                for name in REALTIME_EXPECTED_EVENTS
                for event in events if event["event_name"] == name
            ] + [
                {"event_name": name, "row_returned": False, "event_count": None}
                for name in REALTIME_EXPECTED_EVENTS
                if name not in {event["event_name"] for event in events}
            ] + [
                {"event_name": event["event_name"], "row_returned": True,
                 "event_count": event["event_count"]}
                for event in events
                if event["event_name"].startswith(REALTIME_FEATURE_PREFIXES)
                and event["event_name"] not in REALTIME_EXPECTED_EVENTS
            ],
            "row_count": getattr(response, "row_count", len(events)),
            "stream_grouped": True,
        }

    def fetch_brushing_activity(self, *, start_date: date, end_date: date,
                                property_id: str = DEV_PROPERTY_ID,
                                stream_id: str = DEV_STREAM_ID) -> dict[str, Any]:
        if property_id == PRODUCTION_PROPERTY_ID or property_id != DEV_PROPERTY_ID:
            raise ValueError("Live GA4 is restricted to the BrushBeats Dev property")
        if stream_id != DEV_STREAM_ID:
            raise ValueError("Historical GA4 is restricted to the verified BrushBeats Dev Web stream")
        today = _toronto_time(datetime.now(timezone.utc)).date()
        if start_date > end_date or end_date >= today:
            raise ValueError("Historical activity must use a valid range ending before today in Toronto")
        if (end_date - start_date).days >= 90:
            raise ValueError("Historical activity is limited to 90 days")

        try:
            client = self._client()
            request = RunReportRequest(
                property=f"properties/{DEV_PROPERTY_ID}",
                date_ranges=[DateRange(start_date=start_date.isoformat(), end_date=end_date.isoformat())],
                dimensions=[Dimension(name="date"), Dimension(name="eventName")],
                metrics=[Metric(name="eventCount")],
                dimension_filter=_stream_filter(stream_id),
                limit=10000,
            )
            response = client.run_report(request=request, timeout=10, retry=None)
        except LiveGA4Error:
            raise
        except (DefaultCredentialsError, RefreshError, Unauthenticated) as exc:
            raise LiveGA4Error("authentication_error", type(exc).__name__) from None
        except Exception as exc:
            raise LiveGA4Error("api_error", type(exc).__name__) from None

        try:
            daily_events: dict[date, dict[str, int]] = {}
            totals: dict[str, int] = {}
            for row in response.rows:
                row_date = datetime.strptime(row.dimension_values[0].value, "%Y%m%d").date()
                event_name = row.dimension_values[1].value
                if not event_name.startswith("brushing_"):
                    continue
                count = int(row.metric_values[0].value)
                daily_events.setdefault(row_date, {})[event_name] = count
                totals[event_name] = totals.get(event_name, 0) + count
        except (AttributeError, IndexError, TypeError, ValueError) as exc:
            raise LiveGA4Error("api_error", f"MalformedResponse:{type(exc).__name__}") from None

        daily_rows = []
        cursor = start_date
        while cursor <= end_date:
            events_for_date = daily_events.get(cursor, {})
            starts = "brushing_started" in events_for_date
            completions = "brushing_completed" in events_for_date
            daily_rows.append({
                "date": cursor.isoformat(),
                "starts": {"row_returned": starts,
                           "event_count": events_for_date.get("brushing_started")},
                "completions": {"row_returned": completions,
                                "event_count": events_for_date.get("brushing_completed")},
                "no_brushing_rows": not bool(events_for_date),
            })
            cursor += timedelta(days=1)

        return {
            "state": "ready",
            "source": "Live GA4 Data API",
            "property_id": DEV_PROPERTY_ID,
            "property_name": DEV_PROPERTY_NAME,
            "stream_id": DEV_STREAM_ID,
            "stream_name": DEV_STREAM_NAME,
            "measurement_id": DEV_MEASUREMENT_ID,
            "time_zone": "America/Toronto",
            "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "fetched_at": _toronto_time(self._clock()).isoformat(),
            "dimensions": ["date", "eventName"],
            "metrics": ["eventCount"],
            "stream_filter": {"field": "streamId", "value": DEV_STREAM_ID},
            "events": [{"event_name": name, "row_returned": True, "event_count": count}
                       for name, count in sorted(totals.items())],
            "daily_rows": daily_rows,
            "row_count": getattr(response, "row_count", None),
            "returned_brushing_row_count": sum(len(events) for events in daily_events.values()),
        }


def build_brushing_activity_report(*, workspace: str, start_date: date, end_date: date,
                                   adapter: LiveGA4Dev | None = None) -> dict[str, Any]:
    if workspace != "brushbeats":
        raise ValueError("Live GA4 is available only for the BrushBeats development workspace")
    report_id = f"brushbeats-dev-brushing-{start_date:%Y%m%d}-{end_date:%Y%m%d}"
    report: dict[str, Any] = {
        "report_id": report_id,
        "workspace": DEV_PROPERTY_NAME,
        "site": DEV_SITE,
        "environment": "development",
        "mode": "live_ga4_brushing_activity",
        "synthetic": False,
    }
    try:
        report["ga4"] = (adapter or LiveGA4Dev()).fetch_brushing_activity(
            start_date=start_date, end_date=end_date,
        )
    except ValueError:
        raise
    except LiveGA4Error as exc:
        report["ga4"] = {
            "state": exc.state,
            "source": "Live GA4 Data API",
            "property_id": DEV_PROPERTY_ID,
            "property_name": DEV_PROPERTY_NAME,
            "stream_id": DEV_STREAM_ID,
            "stream_name": DEV_STREAM_NAME,
            "measurement_id": DEV_MEASUREMENT_ID,
            "time_zone": "America/Toronto",
            "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "fetched_at": _toronto_time(datetime.now(timezone.utc)).isoformat(),
            "error_class": exc.error_class,
            "dimensions": ["date", "eventName"],
            "metrics": ["eventCount"],
            "stream_filter": {"field": "streamId", "value": DEV_STREAM_ID},
            "events": [],
            "daily_rows": [],
        }
    return report


def build_live_report(*, workspace: str, property_id: str | None = None,
                      start_date: date = REPORT_DATE, end_date: date = REPORT_DATE,
                      adapter: LiveGA4Dev | None = None) -> dict[str, Any]:
    if workspace != "brushbeats":
        raise ValueError("Live GA4 is available only for the BrushBeats development workspace")
    if property_id is not None and property_id != DEV_PROPERTY_ID:
        raise ValueError("Live GA4 is restricted to BrushBeats Dev; production is rejected")
    report = {
        "report_id": "live-brushbeats-dev-2026-12-04",
        "workspace": "BrushBeats Dev",
        "site": DEV_SITE,
        "environment": "development",
        "mode": "live_ga4",
        "synthetic": False,
        "window": {"start": start_date.isoformat(), "end": end_date.isoformat()},
    }
    live_adapter = adapter or LiveGA4Dev()
    try:
        report["ga4"] = live_adapter.fetch(
            property_id=DEV_PROPERTY_ID, start_date=start_date, end_date=end_date,
        )
    except ValueError:
        raise
    except LiveGA4Error as exc:
        report["ga4"] = {
            "state": exc.state,
            "source": "Live GA4",
            "property_id": DEV_PROPERTY_ID,
            "property_name": DEV_PROPERTY_NAME,
            "stream_name": DEV_STREAM_NAME,
            "stream_id": DEV_STREAM_ID,
            "site": DEV_SITE,
            "time_zone": "America/Toronto",
            "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "fetched_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "error_class": exc.error_class,
            "events": [],
            "tracked_events": [],
        }
    try:
        report["realtime"] = live_adapter.fetch_realtime()
    except ValueError:
        raise
    except LiveGA4Error as exc:
        report["realtime"] = {
            "state": exc.state,
            "source": "Live GA4 Realtime",
            "property_id": DEV_PROPERTY_ID,
            "property_name": DEV_PROPERTY_NAME,
            "stream_id": DEV_STREAM_ID,
            "stream_name": DEV_STREAM_NAME,
            "measurement_id": DEV_MEASUREMENT_ID,
            "time_zone": "America/Toronto",
            "window": {"start_minutes_ago": 29, "end_minutes_ago": 0,
                       "label": "Last 30 minutes"},
            "fetched_at": _toronto_time(datetime.now(timezone.utc)).isoformat(),
            "error_class": exc.error_class,
            "events": [],
            "featured_events": [],
        }
    return report
