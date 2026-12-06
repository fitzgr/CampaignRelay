"""Bounded read-only real-advertiser reporting contract, exercised with mocks."""
from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from threading import Lock
from typing import Literal, Protocol
from zoneinfo import ZoneInfo

from google.api_core.exceptions import DeadlineExceeded, PermissionDenied, ResourceExhausted, Unauthenticated

from campaignrelay.ads_trial import QUERY, TIMEOUT_SECONDS, AdsProbeDenied, AdsScope

METADATA_QUERY = QUERY.replace("customer.manager", "customer.manager, customer.currency_code, customer.time_zone")
Status = Literal["complete", "empty", "denied", "unexpected_response", "timeout", "quota", "unavailable"]


@dataclass(frozen=True)
class ReportingBinding:
    scope: AdsScope
    customer_id: str = field(repr=False)
    campaign_id: str = field(repr=False)
    currency: str
    time_zone: str
    start: date
    end: date
    expires: datetime

    def __post_init__(self) -> None:
        if (
            self.scope.environment != "development"
            or not self.scope.tenant.strip()
            or not self.scope.application.strip()
            or not re.fullmatch(r"[0-9]{10}", self.customer_id)
            or not re.fullmatch(r"[1-9][0-9]{0,18}", self.campaign_id)
            or not re.fullmatch(r"[A-Z]{3}", self.currency)
            or type(self.start) is not date
            or type(self.end) is not date
            or self.end - self.start != timedelta(days=6)
            or self.expires.utcoffset() is None
        ):
            raise ValueError("Invalid Ads reporting binding")
        ZoneInfo(self.time_zone)


class Customer(Protocol):
    @property
    def id(self) -> int: ...
    @property
    def test_account(self) -> bool: ...
    @property
    def manager(self) -> bool: ...
    @property
    def currency_code(self) -> str: ...
    @property
    def time_zone(self) -> str: ...


class Campaign(Protocol):
    @property
    def id(self) -> int: ...


class Metrics(Protocol):
    @property
    def impressions(self) -> int: ...
    @property
    def clicks(self) -> int: ...
    @property
    def cost_micros(self) -> int: ...
    @property
    def conversions(self) -> float: ...


class Row(Protocol):
    @property
    def customer(self) -> Customer: ...
    @property
    def campaign(self) -> Campaign: ...
    @property
    def metrics(self) -> Metrics: ...


class Page(Protocol):
    @property
    def results(self) -> Iterable[Row]: ...
    @property
    def next_page_token(self) -> str: ...


class Pager(Protocol):
    @property
    def pages(self) -> Iterable[Page]: ...


class Search(Protocol):
    def __call__(
        self, *, customer_id: str, query: str, retry: None, timeout: float
    ) -> Pager: ...


@dataclass(frozen=True)
class CampaignTotals:
    impressions: int
    clicks: int
    cost_micros: int
    ads_conversions: float

    @property
    def ctr(self) -> float | None:
        return self.clicks / self.impressions if self.impressions else None

    @property
    def average_cpc(self) -> float | None:
        return self.cost_micros / 1_000_000 / self.clicks if self.clicks else None

    @property
    def cost_per_conversion(self) -> float | None:
        return self.cost_micros / 1_000_000 / self.ads_conversions if self.ads_conversions else None


@dataclass(frozen=True)
class Report:
    status: Status
    attempts: int
    totals: CampaignTotals | None = field(default=None, repr=False)


class UnexpectedResponse(ValueError):
    pass


class AdsReportingTrial:
    """One trial per instance, with an authoritative binding lookup before each read."""

    def __init__(
        self,
        binding: ReportingBinding,
        search: Search,
        current_binding: Callable[[AdsScope], ReportingBinding | None],
        clock: Callable[[], datetime],
    ) -> None:
        self._binding = binding
        self._search = search
        self._current_binding = current_binding
        self._clock = clock
        self._lock = Lock()
        self._used = False
        self._attempts = 0

    def _authorize(self, scope: AdsScope) -> None:
        now = self._clock()
        if (
            scope != self._binding.scope
            or self._binding.expires <= now
            or self._binding.end >= now.astimezone(ZoneInfo(self._binding.time_zone)).date()
            or self._current_binding(scope) != self._binding
        ):
            raise AdsProbeDenied("Ads reporting scope denied")

    def _read(self, scope: AdsScope, query: str) -> Row | None:
        self._authorize(scope)
        self._attempts += 1
        pager = self._search(
            customer_id=self._binding.customer_id, query=query, retry=None, timeout=TIMEOUT_SECONDS
        )
        page = next(iter(pager.pages), None)
        if page is None or page.next_page_token:
            raise UnexpectedResponse()
        rows = iter(page.results)
        result = next(rows, None)
        if next(rows, None) is not None:
            raise UnexpectedResponse()
        # A revoked binding must not receive data from a call already in flight.
        self._authorize(scope)
        return result

    def _report(self, scope: AdsScope) -> Report:
        binding = self._binding
        row = self._read(scope, METADATA_QUERY)
        if row is None:
            raise UnexpectedResponse()
        customer = row.customer
        if (
            str(customer.id) != binding.customer_id
            or customer.test_account is not False
            or customer.manager is not False
            or customer.currency_code != binding.currency
            or customer.time_zone != binding.time_zone
        ):
            raise UnexpectedResponse()
        row = self._read(
            scope,
            "SELECT campaign.id, metrics.impressions, metrics.clicks, metrics.cost_micros, "
            "metrics.conversions FROM campaign "
            f"WHERE campaign.id = {binding.campaign_id} "
            f"AND segments.date BETWEEN '{binding.start.isoformat()}' AND '{binding.end.isoformat()}' LIMIT 1",
        )
        if row is None:
            return Report("empty", self._attempts)
        if str(row.campaign.id) != binding.campaign_id:
            raise UnexpectedResponse()
        metrics = row.metrics
        counts = (metrics.impressions, metrics.clicks, metrics.cost_micros)
        if (
            any(type(value) is not int or value < 0 for value in counts)
            or type(metrics.conversions) not in (int, float)
            or not math.isfinite(metrics.conversions)
            or metrics.conversions < 0
        ):
            raise UnexpectedResponse()
        return Report("complete", self._attempts, CampaignTotals(*counts, metrics.conversions))

    def report(self, scope: AdsScope) -> Report:
        with self._lock:
            if self._used or scope != self._binding.scope:
                return Report("denied", 0)
            self._used = True
        try:
            return self._report(scope)
        except (AdsProbeDenied, PermissionDenied, Unauthenticated):
            return Report("denied", self._attempts)
        except UnexpectedResponse:
            return Report("unexpected_response", self._attempts)
        except (DeadlineExceeded, TimeoutError):
            return Report("timeout", self._attempts)
        except ResourceExhausted:
            return Report("quota", self._attempts)
        except Exception:
            return Report("unavailable", self._attempts)
