"""Local, tenant-bound analytics endpoints and dashboard."""
from __future__ import annotations

import base64
import binascii
from datetime import datetime, timezone
from enum import IntEnum
from html import escape
from importlib.resources import files
import os
import re
from secrets import compare_digest
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from campaignrelay import pilot
from campaignrelay.build_ui import page_header, pilot_navigation, pilot_runtime
from campaignrelay.live_ga4 import DEV_PROPERTY_ID, DEV_STREAM_ID, EVENT_NAMES, LiveGA4Dev, LiveGA4Error

router = APIRouter()


class Days(IntEnum):
    DAILY = 1
    WEEKLY = 7
    MONTHLY = 30


WORKSPACE = "brushbeats"
ENVIRONMENT = "development"
LATENCY = (
    "GA4 standard reports can change as processing completes, typically within 24–48 hours. "
    "The fetch timestamp is when CampaignRelay read GA4, not when GA4 finished processing."
)
VIDEO_EVENTS = ("video_progress", "video_complete")
OPTIONAL_VIDEO_DIAGNOSTICS = tuple(f"en.{name}" for name in VIDEO_EVENTS)
TRACKED_EVENTS = (*EVENT_NAMES, "song_selected", "bpm_calculated", *VIDEO_EVENTS,
                  "routine_reminder_settings_opened", "routine_reminder_added",
                  "routine_reminder_enabled_changed", "routine_reminder_frequency_changed",
                  "routine_reminder_message_set", "routine_reminders_shown",
                  "reminder_scheduled", "reminder_sent", "reminder_opened",
                  "reminder_configured", "reminder_displayed")
EVENT_STATUS_GUIDE = (
    "Observed means GA4 returned a positive count. Zero means GA4 explicitly returned zero. "
    "Not observed means no row was returned in this window. This can reflect activity, "
    "instrumentation, or processing latency. Confirm a reporting delay by comparing an earlier "
    "snapshot with a later report that covers the same activity window and stream. "
    "Unavailable means coverage was incomplete or the provider could not return data."
)
ANALYTICS_CSS = files("campaignrelay").joinpath("analytics.css").read_text(encoding="utf-8")
TORONTO = ZoneInfo("America/Toronto")
METRIC_LABELS = {
    "activeUsers": "Active users", "sessions": "Sessions",
    "screenPageViews": "Page views", "eventCount": "Events",
}


def analytics_mode() -> str:
    mode = os.getenv("CAMPAIGNRELAY_GA4_MODE", "fixture").strip().lower()
    if mode not in {"fixture", "live"}:
        raise HTTPException(503, "The server analytics mode is invalid")
    return mode


def authenticated(header: str) -> bool:
    password = os.getenv("CAMPAIGNRELAY_LOCAL_ANALYTICS_PASSWORD", "")
    scheme, _, encoded = header.partition(" ")
    if len(password) < 32 or not password.isascii() or scheme.lower() != "basic":
        return False
    try:
        supplied = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        return False
    return compare_digest(supplied, f"{WORKSPACE}:{password}".encode())


def _authorize_binding(workspace: str, environment: str, property_id: str, stream_id: str) -> None:
    requested = workspace, environment, property_id, stream_id
    if requested != (WORKSPACE, ENVIRONMENT, DEV_PROPERTY_ID, DEV_STREAM_ID):
        if pilot_runtime():
            reason = "property" if property_id != DEV_PROPERTY_ID else "stream"
            pilot.AUDIT.warning("pilot_access decision=denied reason=%s", reason)
        raise HTTPException(403, "This connection is restricted to the authorized development binding")


def _configured_events(variable: str, default: str) -> tuple[str, ...]:
    names = tuple(name.strip() for name in os.getenv(variable, default).split(","))
    if len(names) > 10 or len(set(names)) != len(names) or any(
        not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]{0,79}", name) for name in names
    ):
        raise HTTPException(503, "The server analytics event configuration is invalid")
    return names


def configured_goals() -> tuple[str, ...]:
    return _configured_events("CAMPAIGNRELAY_GA4_GOALS", "brushing_completed,flossing_completed")


def configured_funnel() -> tuple[str, ...]:
    steps = _configured_events("CAMPAIGNRELAY_GA4_FUNNEL", "brushing_started,brushing_completed")
    if len(steps) < 2:
        raise HTTPException(503, "A configured funnel requires at least two steps")
    return steps


def tracked_events() -> tuple[str, ...]:
    value = os.getenv("CAMPAIGNRELAY_GA4_EXTRA_EVENTS")
    if not value:
        return TRACKED_EVENTS
    extra = _configured_events("CAMPAIGNRELAY_GA4_EXTRA_EVENTS", "")
    return tuple(dict.fromkeys((*TRACKED_EVENTS, *extra)))


def _disconnected(reason: str) -> dict[str, Any]:
    return {
        "state": "DISCONNECTED", "reason": reason,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "data_status": "unavailable",
    }


def _event(name: str, counts: dict[str, int], limited: bool = False) -> dict[str, Any]:
    count = counts.get(name)
    if count is None:
        status = "unavailable" if limited else "not_observed"
    else:
        status = "zero" if count == 0 else "observed"
    return {"event": name, "count": count, "status": status}


def _event_inventory(counts: dict[str, int], limited: bool) -> dict[str, Any]:
    names = tracked_events()
    return {
        "events": [_event(name, counts, limited) for name in names if name not in OPTIONAL_VIDEO_DIAGNOSTICS],
        "diagnostic_events": [
            _event(name, counts, limited) for name in OPTIONAL_VIDEO_DIAGNOSTICS if name in names
        ],
        "event_coverage_limited": limited,
        "instrumentation_note": EVENT_STATUS_GUIDE,
    }


def _retrieved_at_toronto(stamp: str) -> str:
    return datetime.fromisoformat(stamp).astimezone(TORONTO).strftime("%Y-%m-%d %H:%M:%S %Z")


def _completion_rate(steps: tuple[str, ...], counts: dict[str, int], limited: bool) -> float | None:
    if limited or any(step not in counts for step in steps):
        return None
    ordered = [counts[step] for step in steps]
    if ordered[0] <= 0 or any(n < 0 for n in ordered) or ordered != sorted(ordered, reverse=True):
        return None
    return round(100 * ordered[-1] / ordered[0], 1)


@router.get("/api/analytics/{workspace}/{environment}/connection")
def connection(workspace: str, environment: str, property_id: str = DEV_PROPERTY_ID,
               stream_id: str = DEV_STREAM_ID) -> dict[str, Any]:
    _authorize_binding(workspace, environment, property_id, stream_id)
    if analytics_mode() == "fixture":
        return _disconnected("Live GA4 is disabled on this server")
    try:
        evidence = LiveGA4Dev().fetch_dashboard(
            days=30, property_id=property_id, stream_id=stream_id, connection_only=True,
        )
    except LiveGA4Error as exc:
        return _disconnected(exc.state)
    return {
        "state": "LIVE GA4", "property_id": property_id, "stream_id": stream_id,
        "environment": environment, **evidence,
        "fetched_at_toronto": _retrieved_at_toronto(evidence["fetched_at"]),
        "note": "A successful read confirms property access. An empty result cannot verify stream activity.",
    }


@router.get("/api/analytics/{workspace}/{environment}/report")
def analytics_report(workspace: str, environment: str, days: Days = Days.WEEKLY,
                     property_id: str = DEV_PROPERTY_ID,
                     stream_id: str = DEV_STREAM_ID, today: bool = False) -> dict[str, Any]:
    _authorize_binding(workspace, environment, property_id, stream_id)
    if analytics_mode() == "fixture":
        return {
            "state": "DEMO DATA", "environment": "synthetic",
            "note": "Demo reporting is available in the local readiness dashboard.",
        }

    goals = configured_goals()
    steps = configured_funnel()
    try:
        adapter = LiveGA4Dev()
        report = adapter.fetch_dashboard(
            days=1 if today else days, property_id=property_id, stream_id=stream_id, today=today,
        )
    except LiveGA4Error as exc:
        return _disconnected(exc.state)
    window = report["window"]
    try:
        funnel = adapter.fetch_funnel(start=window["start"], end=window["end"], steps=steps)
        funnel_unavailable = False
    except LiveGA4Error:
        funnel = {}
        funnel_unavailable = True
    counts = report.pop("counts")
    limited = report["event_coverage_limited"]
    return {
        "state": "LIVE GA4", "environment": environment, "property_id": property_id,
        "stream_id": stream_id, **report,
        "fetched_at_toronto": _retrieved_at_toronto(report["fetched_at"]),
        "data_status": "available" if report["metrics"] is not None else "no_rows",
        **_event_inventory(counts, limited),
        "goals": [_event(name, counts, limited) for name in goals],
        "funnel": [_event(name, funnel, funnel_unavailable) for name in steps],
        "funnel_status": "unavailable" if funnel_unavailable else "available",
        "completion_rate_percent": _completion_rate(steps, funnel, limited or funnel_unavailable),
        "funnel_note": "Active users per ordered step in a closed GA4 funnel.",
        "freshness_warning": LATENCY,
    }


@router.get("/api/analytics/{workspace}/{environment}/realtime")
def realtime(workspace: str, environment: str, property_id: str = DEV_PROPERTY_ID,
             stream_id: str = DEV_STREAM_ID) -> dict[str, Any]:
    _authorize_binding(workspace, environment, property_id, stream_id)
    if analytics_mode() == "fixture":
        return _disconnected("Live GA4 is disabled on this server")
    try:
        report = LiveGA4Dev().fetch_realtime(
            property_id=property_id, stream_id=stream_id, include_totals=True,
        )
    except LiveGA4Error as exc:
        return _disconnected(exc.state)
    counts = {event["event_name"]: event["event_count"] for event in report["events"]}
    limited = report["row_count"] > len(report["events"])
    return {
        "state": "LIVE GA4", "environment": environment, "window": report["window"],
        "fetched_at": report["fetched_at"],
        "fetched_at_toronto": _retrieved_at_toronto(report["fetched_at"]),
        "metrics": report["metrics"],
        "data_status": "limited" if limited else ("available" if counts else "no_rows"),
        **_event_inventory(counts, limited),
        "note": "Realtime covers the last 30 minutes. A missing row does not establish zero activity.",
    }


def _event_table(entries: list[dict[str, Any]], metric: str = "Count") -> str:
    rows = "".join(
        f"<tr><td>{escape(entry['event'])}</td><td>"
        f"{entry['count'] if entry['count'] is not None else '—'}</td>"
        f"<td>{escape(entry['status'].replace('_', ' '))}</td></tr>"
        for entry in entries
    )
    return (
        "<div class='table-wrap'><table><thead><tr><th scope='col'>Event</th>"
        f"<th scope='col'>{metric}</th><th scope='col'>Status</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></div>"
    )


def _event_sections(report: dict[str, Any]) -> str:
    coverage_note = ""
    if report["event_coverage_limited"]:
        coverage_note = "<p class='analytics-note'>GA4 returned an incomplete event inventory.</p>"
    diagnostics = report["diagnostic_events"]
    diagnostic_section = ""
    if diagnostics:
        diagnostic_section = (
            "<section class='analytics-card'><h2>Optional video diagnostics</h2>"
            "<p class='analytics-note'>These exact names have separate counts. A missing diagnostic "
            "row does not establish an instrumentation failure.</p>"
            + _event_table(diagnostics) + "</section>"
        )
    return (
        "<section class='analytics-card'><h2>Tracked events</h2>"
        + _event_table(report["events"]) + coverage_note
        + f"<p class='analytics-note'>{escape(report['instrumentation_note'])}</p></section>"
        + diagnostic_section
    )
def _metric_cards(metrics: dict[str, Any] | None, *, realtime_view: bool = False) -> str:
    metrics = metrics or {}
    cards = []
    for key, label in METRIC_LABELS.items():
        missing = "Unavailable (no stream row)"
        if realtime_view and key == "sessions":
            missing = "Unavailable in Realtime"
        cards.append(
            f"<div class='analytics-card'><dt>{label}</dt>"
            f"<dd>{escape(str(metrics.get(key, missing)))}</dd></div>"
        )
    return "<dl class='analytics-metrics'>" + "".join(cards) + "</dl>"


@router.get("/analytics", response_class=HTMLResponse)
def dashboard(days: Days = Days.WEEKLY,
              view: Literal["report", "today", "realtime"] = "report") -> str:
    report = (
        realtime(WORKSPACE, ENVIRONMENT) if view == "realtime" and analytics_mode() == "live"
        else analytics_report(WORKSPACE, ENVIRONMENT, days, today=view == "today")
    )
    base = f"/api/analytics/{WORKSPACE}/{ENVIRONMENT}"
    state = report["state"]
    hosted = pilot_runtime()
    title = "BrushBeats development analytics" if hosted else "CampaignRelay analytics"
    navigation = ""
    if hosted:
        navigation = f"<header class='pilot-masthead'>{pilot_navigation('/analytics')}</header>"
    stylesheet = f"<style>{ANALYTICS_CSS}</style>" if hosted else ""
    current = " aria-current='page'"
    report_links = "".join(
        f"<a href='{link}'{current if selected else ''}>{label}</a>"
        for link, label, selected in (
            ("?view=today", "Today · partial", view == "today"),
            ("?days=1", "Daily", view == "report" and days == Days.DAILY),
            ("?days=7", "7 days", view == "report" and days == Days.WEEKLY),
            ("?days=30", "30 days", view == "report" and days == Days.MONTHLY),
            ("?view=realtime", "Realtime", view == "realtime"),
        )
    )
    body = ""
    if state == "LIVE GA4" and view == "realtime":
        body = (
            "<section class='analytics-card'><h2>Realtime · last 30 minutes</h2>"
            f"<p>Retrieved {escape(report['fetched_at_toronto'])} (America/Toronto)</p>"
            f"<p class='analytics-note'>{escape(report['note'])}</p></section>"
            + _metric_cards(report["metrics"], realtime_view=True)
            + _event_sections(report)
        )
    elif state == "LIVE GA4":
        window = report["window"]
        heading = "Today · partial-day data" if report["partial_day"] else "Completed reporting window"
        rate = report["completion_rate_percent"]
        rate_label = f"{rate:.1f}%" if rate is not None else "Unavailable"
        body += (
            f"<section class='analytics-card'><h2>{heading}</h2>"
            f"<p>BrushBeats Development · {escape(window['start'])} to {escape(window['end'])}</p>"
            f"<p>Retrieved {escape(report['fetched_at_toronto'])} (America/Toronto)</p>"
            f"<p class='analytics-note'>{escape(LATENCY)}</p></section>"
            + _metric_cards(report["metrics"])
            + _event_sections(report)
            + "<section class='analytics-card'><h2>Conversion goals</h2>"
            + _event_table(report["goals"]) + "</section>"
            + "<section class='analytics-card'><h2>Funnel stages</h2>"
            + _event_table(report["funnel"], "Active users")
            + f"<p>Ordered funnel completion rate: {rate_label}</p>"
            + f"<p class='analytics-note'>{escape(report['funnel_note'])}</p></section>"
        )
    elif state == "DEMO DATA":
        if hosted:
            body += (
                "<section class='analytics-card'><h2>Google Analytics connection</h2>"
                "<p><strong>DISCONNECTED</strong> · Live GA4 is disabled on this server.</p>"
                "<p class='analytics-note'>The pilot uses the BrushBeats Development binding. "
                "Open the Synthetic workspace to explore demo metrics.</p></section>"
            )
        else:
            body += "<p><a href='/'>Open the synthetic dashboard</a></p>"
    else:
        body += f"<p>Analytics unavailable ({escape(report['reason'])}).</p>"

    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>CampaignRelay analytics</title>{stylesheet}</head><body>"
        + page_header(state, frontend=True)
        + navigation
        + f"<main class='analytics-shell'><div class='analytics-intro'><h1>{title}</h1>"
        f"<strong class='source-badge' data-state='{escape(state)}'>{escape(state)}</strong></div>"
        f"<nav class='report-window' aria-label='Reporting window'>{report_links}</nav>"
        + body + f"<div class='analytics-actions'><a href='{base}/connection'>Test GA4 connection</a> "
        f"<a href='{base}/realtime'>Last 30 minutes</a></div></main></body></html>"
    )
