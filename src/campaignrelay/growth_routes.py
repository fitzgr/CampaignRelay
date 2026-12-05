"""Same-origin Growth Intelligence for the authorized development binding."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from campaignrelay.analytics import (
    ENVIRONMENT, OPTIONAL_VIDEO_DIAGNOSTICS, TORONTO, VIDEO_EVENTS, WORKSPACE, Days,
    analytics_mode, configured_funnel, configured_goals,
)
from campaignrelay.build_ui import page_header, pilot_navigation, pilot_runtime
from campaignrelay.growth import Event, Profile, Snapshot
from campaignrelay.growth_ui import DEMO_PROFILE, demo_snapshots, render_growth
from campaignrelay.live_ga4 import DEV_PROPERTY_ID, DEV_STREAM_ID, EVENT_NAMES, LiveGA4Dev, LiveGA4Error
from campaignrelay.operational import observe_growth

router = APIRouter()
SCOPE = (WORKSPACE, ENVIRONMENT)
RPC_TIMEOUT = 5
FEATURES = ("song_selected", "bpm_calculated", *VIDEO_EVENTS)


def live_profile() -> Profile:
    goals = tuple(name for name in configured_goals() if name not in OPTIONAL_VIDEO_DIAGNOSTICS)
    events = tuple(Event(name, "Conversion") for name in goals)
    events += tuple(Event(name, "Required") for name in EVENT_NAMES if name not in goals)
    events += tuple(Event(name, "Feature") for name in FEATURES if name not in goals)
    events += tuple(Event(name, "Diagnostic") for name in (*OPTIONAL_VIDEO_DIAGNOSTICS,
                    "routine_reminder_enabled_changed", "routine_reminder_frequency_changed")
                    if name not in goals)
    return Profile("BrushBeats", "Development", events, (
        ("brushing_started", "brushing_completed"), ("flossing_started", "flossing_completed"),
    ))


def _snapshot(report: dict[str, Any], *, now: datetime,
              funnel: tuple[tuple[str, int | None], ...] = (),
              segments: dict[str, dict[str, int]] | None = None) -> Snapshot:
    start = date.fromisoformat(report["window"]["start"])
    end = date.fromisoformat(report["window"]["end"])
    segments = segments or {}
    return Snapshot(
        "LIVE GA4", datetime.fromisoformat(report["fetched_at"]), start, end, not report["partial_day"], SCOPE,
        report["metrics"], report["counts"], report["event_coverage_limited"], funnel,
        channels=segments.get("channels"), audience=segments.get("audience"), features=segments.get("features"),
        processing=now.astimezone(TORONTO).date() - end < timedelta(days=3),
    )


def _live_snapshots(days: int, now: datetime) -> tuple[Snapshot, Snapshot | None]:
    adapter = LiveGA4Dev()
    end = now.astimezone(TORONTO).date() - timedelta(days=1)
    start = end - timedelta(days=days - 1)
    try:
        current = adapter.fetch_dashboard(days=days, property_id=DEV_PROPERTY_ID,
                                          stream_id=DEV_STREAM_ID, rpc_timeout=RPC_TIMEOUT)
    except LiveGA4Error:
        return Snapshot("DISCONNECTED", now, start, end, True, SCOPE), None
    steps = configured_funnel()
    try:
        counts = adapter.fetch_funnel(start=current["window"]["start"], end=current["window"]["end"],
                                      steps=steps, rpc_timeout=RPC_TIMEOUT)
    except LiveGA4Error:
        counts = {}
    funnel = tuple((step, counts.get(step)) for step in steps)
    segments = {}
    if current["metrics"] is not None:
        try:
            segments = adapter.fetch_growth_segments(
                start=date.fromisoformat(current["window"]["start"]), end=date.fromisoformat(current["window"]["end"]),
                features=FEATURES, rpc_timeout=RPC_TIMEOUT,
            )
        except LiveGA4Error:
            pass
    snapshot = _snapshot(current, now=now, funnel=funnel, segments=segments)
    try:
        previous = adapter.fetch_dashboard(days=days, property_id=DEV_PROPERTY_ID,
                                           stream_id=DEV_STREAM_ID, previous=True, rpc_timeout=RPC_TIMEOUT)
    except LiveGA4Error:
        return snapshot, None
    return snapshot, _snapshot(previous, now=now)


@router.get("/growth", response_class=HTMLResponse)
def growth_dashboard(days: Days = Days.WEEKLY) -> str:
    with observe_growth(days) as observation:
        current, previous, html = _render_dashboard(days)
        if current.source == "DISCONNECTED":
            observation.outcome = "disconnected"
        elif current.source == "DEMO DATA":
            observation.outcome = "fixture"
        elif (current.metrics is None or current.limited or previous is None or previous.limited
              or previous.metrics is None or any(count is None for _, count in current.funnel)
              or current.channels is None or current.audience is None or current.features is None):
            observation.outcome = "partial"
        else:
            observation.outcome = "success"
        return html


def _render_dashboard(days: Days) -> tuple[Snapshot, Snapshot | None, str]:
    now = datetime.now(timezone.utc)
    previous: Snapshot | None
    if analytics_mode() == "fixture":
        profile = DEMO_PROFILE
        current, previous = demo_snapshots(now, days)
    else:
        profile = live_profile()
        current, previous = _live_snapshots(days, now)
    nav = pilot_navigation("/growth") if pilot_runtime() else '<nav><a href="/analytics">Analytics</a></nav>'
    windows = "".join(
        f'<a href="?days={value}"{" aria-current=page" if days == value else ""}>{label}</a>'
        for value, label in ((1, "Daily"), (7, "7 days"), (30, "30 days"))
    )
    html = render_growth(
        profile, current, previous, now=now, header=page_header(current.source, frontend=True),
        navigation=nav, window_controls=f'<nav class="report-window" aria-label="Reporting window">{windows}</nav>',
    )
    return current, previous, html
