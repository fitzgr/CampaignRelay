from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

from campaignrelay.growth import Event, Profile, Snapshot, assess

NOW = datetime(2026, 12, 6, 20, tzinfo=timezone.utc)
PROFILE = Profile("Independent app", "Development", (
    Event("started", "Required"), Event("finished", "Conversion"), Event("video_progress", "Feature"),
    Event("en.video_progress", "Diagnostic"), Event("settings_changed", "Diagnostic"),
), (("started", "finished"),))
BASE = Snapshot(
    "LIVE GA4", NOW, date(2026, 12, 5), date(2026, 12, 5), True, ("app", "development"),
    {"activeUsers": 22, "sessions": 0}, {"started": 30, "finished": 20, "video_progress": 8},
    funnel=(("started", 30), ("finished", 15)),
)


def test_exact_event_roles_and_zero_are_independent() -> None:
    result = assess(PROFILE, BASE, now=NOW)
    states = {row.event.name: row.status for row in result.events}
    assert states == {
        "started": "Observed", "finished": "Observed", "video_progress": "Observed",
        "en.video_progress": "Missing row", "settings_changed": "Missing row",
    }
    assert "Ordered cohort completion: 50.0%." in result.engagement
    assert any("finish" in line for line in result.engagement)
    assert [item.title for item in result.recommendations] == ["Review the largest funnel drop-off"]
    rec = result.recommendations[0]
    assert rec.evidence and rec.window == (BASE.start, BASE.end) and rec.retrieved == NOW
    assert rec.profile == PROFILE and rec.limitation and rec.action
    zero = assess(PROFILE, replace(BASE, counts={**BASE.counts, "finished": 0}), now=NOW)
    assert zero.events[1].status == "Explicit zero"
    assert all("50.0%" not in line for line in zero.engagement)


def test_delay_requires_comparable_earlier_inventory() -> None:
    earlier = replace(BASE, retrieved=NOW - timedelta(hours=3), counts={"started": 30})
    result = assess(PROFILE, BASE, earlier=earlier, now=NOW)
    assert result.events[2].status == "Confirmed delayed"
    for invalid in (
        replace(earlier, limited=True), replace(earlier, complete=False),
        replace(earlier, retrieved=NOW), replace(earlier, scope=("other", "development")),
        replace(earlier, counts={"video_progress": 0}), replace(earlier, source="DEMO DATA"),
        replace(earlier, start=date(2026, 12, 4)),
    ):
        assert assess(PROFILE, BASE, earlier=invalid, now=NOW).events[2].status == "Observed"
    possible = replace(earlier, processing=True)
    result = assess(PROFILE, possible, now=NOW)
    assert result.events[1].status == "Missing row · possible processing delay"
    assert result.recommendations[0].title == "Recheck after processing"
    assert "Last retrieval is more than one hour old." in result.health


def test_trend_checks_scope_window_denominators_and_coverage() -> None:
    previous = replace(
        BASE, start=date(2026, 12, 4), end=date(2026, 12, 4),
        metrics={"activeUsers": 20, "sessions": 0}, counts={"started": 29, "finished": 23},
    )
    result = assess(PROFILE, BASE, previous, now=NOW)
    assert "Active users: 22 vs 20 (+10.0%)." in result.overview
    assert "Sessions: 0 vs 0. Sample too small for relative change." in result.overview
    assert result.events[2].change == "Newly observed in this period"
    missing = assess(PROFILE, replace(BASE, counts={}), previous, now=NOW)
    assert missing.events[1].change == "Previously observed"
    assert missing.recommendations[0].title == "Investigate missing measurement"
    for comparison in (
        replace(previous, source="DEMO DATA"), replace(previous, limited=True),
        replace(previous, start=date(2026, 12, 3)), replace(previous, end=date(2026, 12, 3)),
    ):
        assert "+10.0%" not in "".join(assess(PROFILE, BASE, comparison, now=NOW).overview)


def test_disconnected_limited_partial_and_inconsistent_funnels() -> None:
    disconnected = replace(BASE, source="DISCONNECTED", metrics=None, counts={}, funnel=())
    assert assess(PROFILE, disconnected, now=NOW).recommendations[0].title == "Restore analytics connectivity"
    limited = assess(PROFILE, replace(BASE, limited=True), now=NOW)
    assert limited.events[3].status == "Unavailable"
    assert "Ordered funnel rates unavailable for this window." in limited.engagement
    partial = assess(PROFILE, replace(BASE, complete=False), now=NOW)
    assert "Ordered funnel rates unavailable for this window." in partial.engagement
    tiny = assess(PROFILE, replace(BASE, funnel=(("started", 1), ("finished", 1))), now=NOW)
    assert "Ordered funnel sample too small for a completion rate." in tiny.engagement
    conflict = assess(PROFILE, replace(BASE, funnel=(("started", 25), ("finished", 30))), now=NOW)
    assert any("conflict" in line for line in conflict.engagement)
    assert all("drop-off" not in item.title for item in conflict.recommendations)
