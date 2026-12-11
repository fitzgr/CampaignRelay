"""CampaignRelay v1 normalized fixture contracts for offline market research."""
from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    model_validator,
)

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Count = Annotated[int, Field(ge=0)]
Amount = Annotated[float, Field(ge=0, allow_inf_nan=False)]
PositiveAmount = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Rate = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
RelativeIndex = Annotated[int, Field(ge=0, le=100)]
Coverage = Literal["complete", "partial", "unavailable"]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class MarketScope(ContractModel):
    tenant: Label
    application: Label
    environment: Literal["development", "production"]


class MarketQuery(ContractModel):
    scope: MarketScope
    keyword: Label
    geography: Label
    language: Label
    start: date
    end: date
    currency: Currency | None

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        if self.start > self.end:
            raise ValueError("Market period must be ordered")
        return self


def validate_coverage(coverage: Coverage, values: tuple[object, ...]) -> None:
    present = sum(value is not None for value in values)
    expected = "unavailable" if not present else "complete" if present == len(values) else "partial"
    if coverage != expected:
        raise ValueError("Availability and coverage must match the supplied values")


class MarketContract(ContractModel):
    schema_version: Literal["1"]
    query: MarketQuery
    source_revision: Label


class FixtureContract(MarketContract):
    origin: Literal["fixture"]
    retrieved_at: AwareDatetime
    coverage: Coverage


class KeywordHistory(FixtureContract):
    kind: Literal["keyword_history"]
    source: Literal["keyword_planner"]
    average_monthly_searches: Count | None
    competition: Literal["low", "medium", "high"] | None
    low_bid: Amount | None
    high_bid: Amount | None

    @model_validator(mode="after")
    def validate_metrics(self) -> Self:
        if self.query.currency is None or self.query.end >= self.retrieved_at.date():
            raise ValueError("Keyword history requires currency and a completed period")
        if (self.low_bid is None) != (self.high_bid is None) or (
            self.low_bid is not None and self.high_bid is not None and self.low_bid > self.high_bid
        ):
            raise ValueError("Bid bounds must be paired and ordered")
        validate_coverage(self.coverage, (
            self.average_monthly_searches, self.competition, self.low_bid, self.high_bid,
        ))
        return self


class KeywordForecast(FixtureContract):
    kind: Literal["keyword_forecast"]
    source: Literal["keyword_planner"]
    budget: Amount
    forecast_impressions: Amount | None
    forecast_clicks: Amount | None
    forecast_cost: Amount | None

    @model_validator(mode="after")
    def validate_forecast(self) -> Self:
        if self.query.currency is None or self.query.start < self.retrieved_at.date():
            raise ValueError("A forecast requires currency and a prospective period")
        if (
            self.forecast_clicks is not None and self.forecast_impressions is not None
            and self.forecast_clicks > self.forecast_impressions
        ):
            raise ValueError("Forecast clicks exceed forecast impressions")
        validate_coverage(self.coverage, (
            self.forecast_impressions, self.forecast_clicks, self.forecast_cost,
        ))
        return self


class TrendPoint(ContractModel):
    day: date
    relative_index: RelativeIndex | None


class RelativeTrends(FixtureContract):
    kind: Literal["relative_trends"]
    source: Literal["trends"]
    points: tuple[TrendPoint, ...]

    @model_validator(mode="after")
    def validate_series(self) -> Self:
        if self.query.currency is not None or self.query.end > self.retrieved_at.date():
            raise ValueError("A Trends series requires a historical period and no currency")
        days = tuple(point.day for point in self.points)
        if (
            len(days) != (self.query.end - self.query.start).days + 1
            or days != tuple(sorted(set(days)))
            or days[0] != self.query.start or days[-1] != self.query.end
        ):
            raise ValueError("Trends fixtures require one ordered entry per day")
        validate_coverage(self.coverage, tuple(point.relative_index for point in self.points))
        return self


class SimulationAssumptions(ContractModel):
    budget: Amount
    cost_per_click: PositiveAmount
    conversion_rate: Rate


class CampaignSimulation(MarketContract):
    kind: Literal["campaign_simulation"]
    source: Literal["campaignrelay"]
    origin: Literal["hypothetical"]
    edited_at: AwareDatetime
    assumptions: SimulationAssumptions

    @model_validator(mode="after")
    def validate_currency(self) -> Self:
        if self.query.currency is None:
            raise ValueError("A campaign simulation requires a currency")
        return self

    def edit(
        self, query: MarketQuery, assumptions: SimulationAssumptions, edited_at: datetime
    ) -> CampaignSimulation:
        if query != self.query:
            raise ValueError("Simulation query scope denied")
        return CampaignSimulation.model_validate({
            **self.model_dump(), "assumptions": assumptions, "edited_at": edited_at,
        })


FixtureRecord = Annotated[
    KeywordHistory | KeywordForecast | RelativeTrends, Field(discriminator="kind")
]
MarketRecord = Annotated[
    KeywordHistory | KeywordForecast | RelativeTrends | CampaignSimulation,
    Field(discriminator="kind"),
]
_fixture_contract: TypeAdapter[FixtureRecord] = TypeAdapter(FixtureRecord)
_market_contract: TypeAdapter[MarketRecord] = TypeAdapter(MarketRecord)
_forecast_budget: TypeAdapter[Amount] = TypeAdapter(Amount)


def parse_market_record(payload: str | bytes) -> MarketRecord:
    """Validate a wire record using CampaignRelay's schema."""
    return _market_contract.validate_json(payload)


class MarketFixtureAdapter:
    """Serve validated normalized fixtures by exact query and contract type."""

    def __init__(self, fixtures: tuple[str | bytes, ...]) -> None:
        self._records: dict[tuple[str, MarketQuery, float | None], FixtureRecord] = {}
        for payload in fixtures:
            record = _fixture_contract.validate_json(payload)
            budget = record.budget if isinstance(record, KeywordForecast) else None
            key = (record.kind, record.query, budget)
            if key in self._records:
                raise ValueError("Duplicate market fixture")
            self._records[key] = record

    def history(self, query: MarketQuery) -> KeywordHistory:
        result = self._records.get(("keyword_history", query, None))
        if not isinstance(result, KeywordHistory):
            raise LookupError("No historical keyword fixture for this query")
        return result

    def forecast(self, query: MarketQuery, *, budget: float) -> KeywordForecast:
        validated_budget = _forecast_budget.validate_python(budget, strict=True)
        result = self._records.get(("keyword_forecast", query, validated_budget))
        if not isinstance(result, KeywordForecast):
            raise LookupError("No keyword forecast fixture for this query")
        return result

    def trends(self, query: MarketQuery) -> RelativeTrends:
        result = self._records.get(("relative_trends", query, None))
        if not isinstance(result, RelativeTrends):
            raise LookupError("No relative Trends fixture for this query")
        return result
