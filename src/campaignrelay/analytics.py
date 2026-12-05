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
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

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
TRACKED_EVENTS = (*EVENT_NAMES, "video_progress", "video_complete",
                  "reminder_scheduled", "reminder_sent", "reminder_opened")
ANALYTICS_CSS = files("campaignrelay").joinpath("analytics.css").read_text(encoding="utf-8")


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
        raise HTTPException(403, "This connection is restricted to the authorized development binding")


def _configured_events(variable: str, default: str) -> tuple[str, ...]:
    names = tuple(name.strip() for name in os.getenv(variable, default).split(","))
    if len(names) > 10 or len(set(names)) != len(names) or any(
        not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", name) for name in names
    ):
        raise HTTPException(503, "The server analytics event configuration is invalid")
    return names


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
        "note": "A successful read confirms property access. An empty result cannot verify stream activity.",
    }


@router.get("/api/analytics/{workspace}/{environment}/report")
def analytics_report(workspace: str, environment: str, days: Days = Days.WEEKLY,
                     property_id: str = DEV_PROPERTY_ID,
                     stream_id: str = DEV_STREAM_ID) -> dict[str, Any]:
    _authorize_binding(workspace, environment, property_id, stream_id)
    if analytics_mode() == "fixture":
        return {
            "state": "DEMO DATA", "environment": "synthetic",
            "note": "Demo reporting is available in the local readiness dashboard.",
        }

    goals = _configured_events("CAMPAIGNRELAY_GA4_GOALS", "brushing_completed,flossing_completed")
    steps = _configured_events("CAMPAIGNRELAY_GA4_FUNNEL", "brushing_started,brushing_completed")
    if len(steps) < 2:
        raise HTTPException(503, "A configured funnel requires at least two steps")
    try:
        adapter = LiveGA4Dev()
        report = adapter.fetch_dashboard(days=days, property_id=property_id, stream_id=stream_id)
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
        "data_status": "available" if report["metrics"] is not None else "no_rows",
        "events": [_event(name, counts, limited) for name in tracked_events()],
        "goals": [_event(name, counts, limited) for name in goals],
        "funnel": [_event(name, funnel, funnel_unavailable) for name in steps],
        "funnel_status": "unavailable" if funnel_unavailable else "available",
        "funnel_note": "Active users per ordered step in a closed GA4 funnel.",
        "instrumentation_note": (
            "Not observed means GA4 returned no row. Possible causes include inactive or missing "
            "instrumentation, no recent activity, or processing latency."
        ),
        "freshness_warning": LATENCY,
    }


@router.get("/api/analytics/{workspace}/{environment}/realtime")
def realtime(workspace: str, environment: str, property_id: str = DEV_PROPERTY_ID,
             stream_id: str = DEV_STREAM_ID) -> dict[str, Any]:
    _authorize_binding(workspace, environment, property_id, stream_id)
    if analytics_mode() == "fixture":
        return _disconnected("Live GA4 is disabled on this server")
    try:
        report = LiveGA4Dev().fetch_realtime(property_id=property_id, stream_id=stream_id)
    except LiveGA4Error as exc:
        return _disconnected(exc.state)
    counts = {event["event_name"]: event["event_count"] for event in report["events"]}
    return {
        "state": "LIVE GA4", "environment": environment, "window": report["window"],
        "fetched_at": report["fetched_at"],
        "events": [_event(name, counts) for name in tracked_events()],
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


@router.get("/analytics", response_class=HTMLResponse)
def dashboard(days: Days = Days.WEEKLY) -> str:
    report = analytics_report(WORKSPACE, ENVIRONMENT, days)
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
        f"<a href='?days={window.value}'{current if window == days else ''}>{label}</a>"
        for window, label in (
            (Days.DAILY, "Daily"), (Days.WEEKLY, "7 days"), (Days.MONTHLY, "30 days"),
        )
    )
    body = ""
    if state == "LIVE GA4":
        window = report["window"]
        metrics = report["metrics"] or {}
        labels = {"activeUsers": "Active users", "sessions": "Sessions",
                  "screenPageViews": "Page views", "eventCount": "Events"}
        body += (
            "<section class='analytics-card'><h2>Reporting window</h2>"
            f"<p>BrushBeats Development · {escape(window['start'])} to {escape(window['end'])}</p>"
            f"<p>Fetched at {escape(report['fetched_at'])}</p>"
            f"<p class='analytics-note'>{escape(LATENCY)}</p></section>"
            + "<dl class='analytics-metrics'>" + "".join(
                f"<div class='analytics-card'><dt>{label}</dt>"
                f"<dd>{escape(str(metrics.get(key, 'Unavailable (no stream row)')))}</dd></div>"
                for key, label in labels.items()
            ) + "</dl>"
            + "<section class='analytics-card'><h2>Tracked events</h2>"
            + _event_table(report["events"])
            + f"<p class='analytics-note'>{escape(report['instrumentation_note'])}</p></section>"
            + "<section class='analytics-card'><h2>Conversion goals</h2>"
            + _event_table(report["goals"]) + "</section>"
            + "<section class='analytics-card'><h2>Funnel stages</h2>"
            + _event_table(report["funnel"], "Active users")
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
