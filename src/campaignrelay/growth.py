"""Deterministic growth findings from scoped, aggregate snapshots."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Literal, Protocol

Source = Literal["LIVE GA4", "DEMO DATA", "DISCONNECTED"]
Priority = Literal["High", "Medium", "Low"]
MIN_SAMPLE = 20


@dataclass(frozen=True)
class Event:
    name: str
    role: Literal["Required", "Conversion", "Feature", "Diagnostic"]


@dataclass(frozen=True)
class Profile:
    application: str
    environment: str
    events: tuple[Event, ...]
    routines: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Snapshot:
    source: Source
    retrieved: datetime
    start: date
    end: date
    complete: bool
    scope: tuple[str, str]
    metrics: dict[str, int] | None = None
    counts: dict[str, int] = field(default_factory=dict)
    limited: bool = False
    funnel: tuple[tuple[str, int | None], ...] = ()
    channels: dict[str, int] | None = None
    audience: dict[str, int] | None = None
    features: dict[str, int] | None = None
    processing: bool = False


@dataclass(frozen=True)
class EventHealth:
    event: Event
    status: str
    change: str = ""


@dataclass(frozen=True)
class Recommendation:
    title: str
    evidence: tuple[str, ...]
    profile: Profile
    window: tuple[date, date]
    confidence: str
    limitation: str
    priority: Priority
    benefit: str
    effort: str
    action: str
    retrieved: datetime


@dataclass(frozen=True)
class Assessment:
    health: tuple[str, ...]
    events: tuple[EventHealth, ...]
    overview: tuple[str, ...]
    engagement: tuple[str, ...]
    advertising: tuple[str, ...]
    recommendations: tuple[Recommendation, ...]


class ExplanationProvider(Protocol):
    """Optional future interpretation of calculated findings. No implementation is configured."""

    def explain(self, recommendation: Recommendation) -> str: ...


def _complete(report: Snapshot) -> bool:
    return report.source != "DISCONNECTED" and report.complete and not report.limited


def _adjacent(current: Snapshot, previous: Snapshot | None) -> bool:
    return (
        previous is not None and _complete(current) and _complete(previous)
        and current.scope == previous.scope and current.source == previous.source
        and previous.end + timedelta(days=1) == current.start
        and previous.end - previous.start == current.end - current.start
    )


def _state(report: Snapshot, name: str) -> str:
    if report.source == "DISCONNECTED":
        return "Unavailable"
    count = report.counts.get(name)
    if count is not None:
        return "Observed" if count > 0 else "Explicit zero" if count == 0 else "Unavailable"
    return "Unavailable" if report.limited else "Missing row"


def _event_health(
    event: Event, current: Snapshot, previous: Snapshot | None, earlier: Snapshot | None,
) -> EventHealth:
    state = _state(current, event.name)
    if (
        earlier and _complete(current) and _complete(earlier)
        and earlier.scope == current.scope and earlier.source == current.source
        and earlier.retrieved < current.retrieved
        and (earlier.start, earlier.end) == (current.start, current.end)
        and _state(earlier, event.name) == "Missing row" and state == "Observed"
    ):
        return EventHealth(event, "Confirmed delayed")
    if state == "Missing row" and current.processing:
        state = "Missing row · possible processing delay"
    change = ""
    if previous and _adjacent(current, previous):
        change = {
            ("Observed", "Missing row"): "Previously observed",
            ("Missing row", "Observed"): "Newly observed in this period",
        }.get((_state(previous, event.name), _state(current, event.name)), "")
    return EventHealth(event, state, change)


def _trends(current: Snapshot, previous: Snapshot | None) -> list[str]:
    if current.metrics is None:
        return ["Activity metrics unavailable."]
    result = []
    for key, label in (("activeUsers", "Active users"), ("sessions", "Sessions"),
                       ("screenPageViews", "Page views"), ("eventCount", "Events")):
        count = current.metrics.get(key)
        if count is None:
            result.append(f"{label}: unavailable.")
            continue
        prior = (previous.metrics or {}).get(key) if previous and _adjacent(current, previous) else None
        if prior is None:
            result.append(f"{label}: {count:,}. No comparable completed-period value.")
        elif min(prior, count) < MIN_SAMPLE:
            result.append(f"{label}: {count:,} vs {prior:,}. Sample too small for relative change.")
        else:
            result.append(f"{label}: {count:,} vs {prior:,} ({(count - prior) / prior:+.1%}).")
    return result


def _segments(label: str, values: dict[str, int] | None, reliable: bool) -> str:
    if not values or not reliable:
        return f"{label}: comparable aggregate evidence unavailable."
    name, count = max(values.items(), key=lambda item: item[1])
    if count < MIN_SAMPLE:
        return f"{label}: insufficient sample for a leading segment."
    return f"{label}: {name} has the highest reported count ({count:,}). Segment counts may overlap."


def _engagement(profile: Profile, current: Snapshot) -> tuple[list[str], str | None]:
    result: list[str] = []
    if profile.routines and current.source != "DISCONNECTED":
        for name in dict.fromkeys(name for pair in profile.routines for name in pair):
            count = current.counts.get(name)
            result.append(f"{name}: {count:,} event occurrences." if count is not None
                          else f"{name}: {_state(current, name).lower()}.")
        result.append("Event occurrence totals do not establish a user completion rate.")
    values = [count for _, count in current.funnel]
    result.extend(f"{name}: {count:,} users." if count is not None else f"{name}: unavailable."
                  for name, count in current.funnel)
    if not _complete(current) or len(values) < 2 or any(count is None for count in values):
        return [*result, "Ordered funnel rates unavailable for this window."], None
    counts = [count for count in values if count is not None]
    contradicts_events = any(current.counts.get(name) == 0 and count > 0
                             for (name, _), count in zip(current.funnel, counts))
    if contradicts_events or counts[-1] < 0 or any(after > before for before, after in zip(counts, counts[1:])):
        return [*result, "Ordered funnel counts conflict. Review cohort and instrumentation."], None
    if counts[0] < MIN_SAMPLE:
        return [*result, "Ordered funnel sample too small for a completion rate."], None
    result.append(f"Ordered cohort completion: {counts[-1] / counts[0]:.1%}.")
    drops = [(1 - after / before, index) for index, (before, after)
             in enumerate(zip(counts, counts[1:])) if before >= MIN_SAMPLE]
    rate, index = max(drops)
    if rate == 0:
        return result, None
    step, next_step = current.funnel[index][0], current.funnel[index + 1][0]
    drop = f"Largest supported drop-off: {step} → {next_step} ({rate:.1%})."
    return [*result, drop], drop


def assess(
    profile: Profile, current: Snapshot, previous: Snapshot | None = None,
    *, earlier: Snapshot | None = None, now: datetime,
) -> Assessment:
    events = tuple(_event_health(event, current, previous, earlier) for event in profile.events)
    conversions = [item for item in events if item.event.role == "Conversion"]
    missing = [item for item in events if item.event.role in {"Required", "Conversion"}
               and item.status.startswith("Missing row")]
    recommendations: list[Recommendation] = []

    def recommend(title: str, evidence: tuple[str, ...], priority: Priority,
                  benefit: str, action: str, limitation: str, confidence: str = "High") -> None:
        recommendations.append(Recommendation(
            title, evidence, profile, (current.start, current.end), confidence, limitation,
            priority, benefit, "Low", action, current.retrieved,
        ))

    health = [f"Source: {current.source}."]
    if current.source == "DISCONNECTED":
        health.append("Provider data unavailable.")
        recommend("Restore analytics connectivity", ("No authorized aggregate report was available.",),
                  "High", "Restore measurement", "Check the approved provider connection.",
                  "The report does not identify the failure cause.")
    elif now - current.retrieved > timedelta(hours=1):
        health.append("Last retrieval is more than one hour old.")
    else:
        health.append("Snapshot retrieved within the last hour.")
    if current.processing and current.source != "DISCONNECTED":
        health.append("GA4 may still process this window. Retrieval time is not processing completion.")
    if not current.complete:
        health.append("Partial reporting window. Trend and completion rate comparisons are disabled.")
    if current.limited:
        health.append("Event inventory coverage is incomplete.")
    if current.metrics is None and current.source != "DISCONNECTED":
        health.append("No stream totals were returned for this window.")
    if current.metrics is not None and current.metrics.get("activeUsers", MIN_SAMPLE) < MIN_SAMPLE:
        health.append(f"Fewer than {MIN_SAMPLE} reported active users. Treat patterns as exploratory.")
    if missing and not current.processing:
        recommend("Investigate missing measurement", tuple(item.event.name for item in missing),
                  "High", "Improve conversion measurement", "Compare a known event with the next complete report.",
                  "Missing rows alone cannot identify an instrumentation defect.", "Medium")
    if missing and current.processing:
        recommend("Recheck after processing", tuple(item.event.name for item in missing),
                  "Medium", "Avoid premature instrumentation changes", "Compare the same window after processing.",
                  "A delay is possible until a comparable later snapshot is available.", "Medium")

    engagement, drop = _engagement(profile, current)
    if drop:
        recommend("Review the largest funnel drop-off", (drop,), "Medium",
                  "Identify friction on the affected step", "Review the user flow at the indicated transition.",
                  "The ordered cohort identifies a location and does not establish cause.", "Medium")
    elif any("counts conflict" in line for line in engagement):
        recommend("Reconcile conflicting funnel evidence", ("The ordered counts conflict with cohort or event evidence.",),
                  "High", "Restore confidence in conversion reporting", "Compare report filters and cohort definitions.",
                  "Provider processing and measurement differences can cause discrepancies.", "Medium")
    reliable = _complete(current)
    overview = _trends(current, previous)
    overview.extend(_segments(label, values, reliable) for label, values in (
        ("Acquisition", current.channels), ("New and returning users", current.audience),
        ("Feature adoption", current.features),
    ))
    if reliable and current.channels:
        channel, count = max(current.channels.items(), key=lambda item: item[1])
        if count >= MIN_SAMPLE:
            recommend("Review acquisition quality", (f"{channel}: {count:,} reported active users.",), "Low",
                      "Identify a channel worth testing", "Compare engagement and conversions for this channel.",
                      "Acquisition volume alone does not establish conversion quality.", "Medium")
    if reliable and current.audience:
        new, returning = (current.audience.get(key, 0) for key in ("New", "Returning"))
        if new >= MIN_SAMPLE and returning >= MIN_SAMPLE and returning < new:
            recommend("Review the return experience", (f"New: {new:,}. Returning: {returning:,}.",),
                      "Low", "Identify a reason to come back", "Review first-use and repeat-use flows.",
                      "Audience mix is not cohort retention.", "Medium")
    if reliable and current.features:
        supported = {name: count for name, count in current.features.items() if count >= MIN_SAMPLE}
        if len(supported) > 1:
            feature = min(supported, key=lambda name: supported[name])
            recommend("Review discoverability of a feature", (f"{feature}: {supported[feature]:,} reported users.",),
                      "Low", "Identify feature entry friction", "Compare the available feature entry points.",
                      "Different exposure and eligibility can explain the counts.", "Medium")
    observed_goals = [item.event.name for item in conversions if item.status in {"Observed", "Confirmed delayed"}]
    if not conversions:
        goal_status = "Define a measurable conversion goal."
    elif reliable and len(observed_goals) == len(conversions):
        goal_status = "Configured conversion events are visible in this window."
    else:
        goal_status = "Verify conversion event coverage before planning a paid experiment."
    landing = "Landing-page engagement is unverified. Aggregate page views do not establish landing-page engagement."
    return Assessment(tuple(health), events, tuple(overview), tuple(engagement), (goal_status, landing),
                      tuple(sorted(recommendations, key=lambda item: ("High", "Medium", "Low").index(item.priority))))
