"""Shared Growth Intelligence presentation and explicitly synthetic demo input."""
from __future__ import annotations

from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from campaignrelay.growth import Event, Profile, Snapshot, assess

TORONTO = ZoneInfo("America/Toronto")
DEMO_PROFILE = Profile("Example Studio", "Synthetic", (
    Event("project_created", "Required"), Event("project_published", "Conversion"),
    Event("template_used", "Feature"), Event("optional_diagnostic", "Diagnostic"),
), (("project_created", "project_published"),))


def demo_snapshots(now: datetime, days: int = 7) -> tuple[Snapshot, Snapshot]:
    end = now.astimezone(TORONTO).date() - timedelta(days=1)
    start = end - timedelta(days=days - 1)
    counts = {"project_created": 38 * days, "project_published": 25 * days, "template_used": 0}
    metrics = {"activeUsers": 46 * days, "sessions": 78 * days, "screenPageViews": 190 * days,
               "eventCount": 375 * days}
    scope = ("example-studio", "synthetic")
    current = Snapshot(
        "DEMO DATA", now, start, end, True, scope, metrics, counts,
        funnel=(("Project created", 34 * days), ("Project published", 21 * days)),
        channels={"Organic Search": 21 * days, "Direct": 19 * days},
        audience={"New": 29 * days, "Returning": 20 * days},
        features={"Editor": 32 * days, "Exports": 20 * days},
    )
    prior = Snapshot(
        "DEMO DATA", now, start - timedelta(days=days), start - timedelta(days=1), True, scope,
        {"activeUsers": 40 * days, "sessions": 70 * days, "screenPageViews": 160 * days,
         "eventCount": 330 * days}, {"project_created": 34 * days, "project_published": 20 * days},
    )
    return current, prior


def _items(entries: tuple[str, ...]) -> str:
    return "<ul>" + "".join(f"<li>{escape(value)}</li>" for value in entries) + "</ul>"


def _section(title: str, body: str) -> str:
    return f'<section class="analytics-card"><h2>{title}</h2>{body}</section>'


def render_growth(
    profile: Profile, current: Snapshot, previous: Snapshot | None, *,
    now: datetime, header: str, navigation: str, window_controls: str = "",
) -> str:
    result = assess(profile, current, previous, now=now)
    css = Path(__file__).with_name("analytics.css").read_text(encoding="utf-8")
    retrieved = current.retrieved.astimezone(TORONTO).strftime("%Y-%m-%d %H:%M:%S %Z")
    window = f"{current.start.isoformat()} to {current.end.isoformat()}"
    event_table = (
        '<div class="table-wrap"><table><thead><tr><th scope="col">Event</th><th scope="col">Role</th>'
        '<th scope="col">Availability</th></tr></thead><tbody>'
        + "".join(
            f'<tr><th scope="row">{escape(item.event.name)}</th><td>{item.event.role}</td>'
            f'<td>{escape(item.status + (" · " + item.change if item.change else ""))}</td></tr>'
            for item in result.events
        ) + "</tbody></table></div>"
    )
    recommendations = "".join(
        f"<article><h3>{escape(item.title)}</h3>"
        f"<p>{item.priority} priority · {item.confidence} confidence · {item.effort} effort</p>"
        + _items(item.evidence)
        + f"<p>{escape(item.limitation)}</p><p>Expected benefit: {escape(item.benefit)}.</p>"
        f'<p class="analytics-note">{escape(profile.application)} · {escape(profile.environment)} · '
        f"{window} · Evidence retrieved {retrieved}</p></article>"
        for item in result.recommendations
    )
    next_actions = tuple(item.action for item in result.recommendations)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>CampaignRelay Growth Intelligence</title><style>{css}</style></head><body>{header}"
        f'<header class="pilot-masthead">{navigation}</header><main class="analytics-shell">'
        '<div class="analytics-intro"><h1>Growth Intelligence</h1>'
        f'<strong class="source-badge" data-state="{current.source}">{current.source}</strong></div>'
        f"<p>{escape(profile.application)} · {escape(profile.environment)} · {window}</p>"
        f"<p>Evidence retrieved {retrieved} (America/Toronto) · Calculated findings</p>"
        + window_controls
        + _section("Analytics Health", _items(result.health) + event_table)
        + '<div class="growth-grid">' + _section("Growth Overview", _items(result.overview))
        + _section("Engagement and Conversion Funnels", _items(result.engagement)) + "</div>"
        + _section("Prioritized Recommendations", recommendations or "<p>No supported recommendations in this window.</p>")
        + _section("Advertising Readiness", _items(result.advertising)
                   + "<p>Planning only. Review measurement and define a success criterion before an experiment.</p>")
        + _section("Suggested Next Actions", _items(next_actions) if next_actions
                   else "<p>Review the next completed reporting window.</p>")
        + "</main></body></html>"
    )
