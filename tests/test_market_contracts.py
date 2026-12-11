import json
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from campaignrelay.market_contracts import (
    CampaignSimulation,
    MarketFixtureAdapter,
    SimulationAssumptions,
    parse_market_record,
)


def fixture(kind="keyword_history", environment="development"):
    base = {
        "kind": kind, "schema_version": "1", "source_revision": "synthetic-v1",
        "query": {
            "scope": {"tenant": "demo", "application": "timer", "environment": environment},
            "keyword": "brushing timer", "geography": "Canada", "language": "English",
            "currency": "CAD", "start": "2026-11-01", "end": "2026-11-02",
        },
    }
    if kind == "campaign_simulation":
        return dict(base, source="campaignrelay", origin="hypothetical",
                    edited_at="2026-12-11T14:00:00Z",
                    assumptions={"budget": 50, "cost_per_click": 1, "conversion_rate": 0.1})
    base.update(origin="fixture", retrieved_at="2026-12-11T14:00:00Z", coverage="partial")
    if kind == "keyword_forecast":
        base["query"].update(start="2027-01-01", end="2027-01-31")
        return dict(base, source="keyword_planner", budget=50,
                    forecast_impressions=50, forecast_clicks=0, forecast_cost=None)
    if kind == "relative_trends":
        base["query"]["currency"] = None
        return dict(base, source="trends", points=[
            {"day": "2026-11-01", "relative_index": 0},
            {"day": "2026-11-02", "relative_index": None},
        ])
    return dict(base, source="keyword_planner", average_monthly_searches=0,
                competition=None, low_bid=None, high_bid=None)


@pytest.mark.parametrize(("kind", "changes"), [
    ("keyword_history", {"schema_version": "2"}),
    ("keyword_history", {"average_monthly_searches": True}),
    ("keyword_history", {"average_monthly_searches": "0"}),
    ("keyword_history", {"coverage": "complete"}),
    ("keyword_history", {"retrieved_at": "2026-12-11T14:00:00"}),
    ("keyword_history", {"low_bid": 2, "high_bid": 1}),
    ("keyword_forecast", {"actual_clicks": 0}),
    ("keyword_forecast", {"forecast_clicks": 51}),
    ("relative_trends", {"points": [{"day": "2026-11-01", "relative_index": 0}]}),
    ("relative_trends", {"points": [
        {"day": "2026-11-01", "relative_index": 101},
        {"day": "2026-11-02", "relative_index": None},
    ]}),
    ("campaign_simulation", {"origin": "fixture"}),
    ("campaign_simulation", {"assumptions": {
        "budget": 50, "cost_per_click": 0, "conversion_rate": 0.1,
    }}),
])
def test_malformed_market_contracts_are_rejected(kind, changes):
    with pytest.raises(ValidationError):
        parse_market_record(json.dumps(fixture(kind) | changes))


@pytest.mark.parametrize(("field", "value"), [
    ("scope", {"tenant": "demo", "application": "timer", "environment": "preview"}),
    ("end", "2026-10-01"), ("end", "2026-12-11"), ("currency", "cad"),
    ("currency", None), ("geography", " "),
])
def test_malformed_query_is_rejected(field, value):
    payload = fixture()
    payload["query"][field] = value
    with pytest.raises(ValidationError):
        parse_market_record(json.dumps(payload))


def test_fixture_reads_are_offline_and_distinguish_zero_from_unavailable():
    history = json.dumps(fixture())
    forecast = json.dumps(fixture("keyword_forecast"))
    trends = json.dumps(fixture("relative_trends"))
    unavailable = json.dumps(fixture(environment="production") | {
        "average_monthly_searches": None, "coverage": "unavailable",
    })
    with patch("socket.socket", side_effect=AssertionError("Unexpected network access")) as network:
        adapter = MarketFixtureAdapter((history, forecast, trends, unavailable))
        dev = adapter.history(parse_market_record(history).query)
        prod = adapter.history(parse_market_record(unavailable).query)
        assert (dev.average_monthly_searches, dev.coverage) == (0, "partial")
        assert (prod.average_monthly_searches, prod.coverage) == (None, "unavailable")
        prediction = adapter.forecast(parse_market_record(forecast).query, budget=50)
        assert (prediction.forecast_clicks, prediction.forecast_cost) == (0, None)
        series = adapter.trends(parse_market_record(trends).query)
        assert [point.relative_index for point in series.points] == [0, None]
        with pytest.raises(LookupError):
            adapter.forecast(prediction.query, budget=100)
        network.assert_not_called()


def test_fixture_adapter_rejects_mismatched_scope_and_targeting():
    payload = fixture()
    encoded = json.dumps(payload)
    adapter = MarketFixtureAdapter((encoded,))
    for key, value in {
        "tenant": "other", "application": "other", "environment": "production",
    }.items():
        foreign = fixture()
        foreign["query"]["scope"][key] = value
        with pytest.raises(LookupError):
            adapter.history(parse_market_record(json.dumps(foreign)).query)
    for key, value in {
        "geography": "France", "language": "French", "currency": "USD",
        "keyword": "different", "end": "2026-11-03",
    }.items():
        foreign = fixture()
        foreign["query"][key] = value
        with pytest.raises(LookupError):
            adapter.history(parse_market_record(json.dumps(foreign)).query)
    with pytest.raises(ValueError, match="Duplicate"):
        MarketFixtureAdapter((encoded, encoded))
    with pytest.raises(ValidationError):
        MarketFixtureAdapter((json.dumps(fixture("campaign_simulation")),))


def test_simulation_edits_are_scoped_and_independent_of_forecasts():
    dev = parse_market_record(json.dumps(fixture("campaign_simulation")))
    prod = parse_market_record(json.dumps(fixture("campaign_simulation", "production")))
    forecast = json.dumps(fixture("keyword_forecast"))
    adapter = MarketFixtureAdapter((forecast,))
    prediction = adapter.forecast(parse_market_record(forecast).query, budget=50)
    assert isinstance(dev, CampaignSimulation) and isinstance(prod, CampaignSimulation)
    edited_at = datetime(2026, 12, 11, 15, tzinfo=timezone.utc)
    assumptions = SimulationAssumptions(budget=75, cost_per_click=2, conversion_rate=0.2)
    edited = dev.edit(dev.query, assumptions, edited_at)
    assert edited.assumptions == assumptions
    assert edited.edited_at == edited_at
    assert dev.assumptions.budget == prod.assumptions.budget == prediction.budget == 50
    assert adapter.forecast(prediction.query, budget=50) == prediction
    with pytest.raises(ValueError, match="scope denied"):
        dev.edit(prod.query, assumptions, edited_at)
