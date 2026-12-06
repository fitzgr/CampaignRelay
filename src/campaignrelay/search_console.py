"""Scoped Search Console Search Analytics request with an injected one-shot transport."""
from __future__ import annotations

import math
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from http.client import HTTPSConnection
from threading import Lock
from typing import Literal, Protocol
from urllib.parse import quote
from zoneinfo import ZoneInfo

from campaignrelay.ads_trial import AdsScope
from campaignrelay.site_health import public_url

READONLY_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
API_ROOT = "https://www.googleapis.com/webmasters/v3/sites/"
TIMEOUT_SECONDS = 10.0
Status = Literal["complete", "empty", "denied", "timeout", "quota", "unavailable", "invalid_response"]


@dataclass(frozen=True)
class SearchBinding:
    scope: AdsScope
    property_url: str = field(repr=False)
    approved_prefix: str = field(repr=False)
    start: date
    end: date
    expires: datetime

    def __post_init__(self) -> None:
        if (
            self.scope.environment != "development"
            or not self.scope.tenant.strip()
            or not self.scope.application.strip()
            or self.property_url != self.approved_prefix
            or not public_url(self.property_url)
            or not self.property_url.endswith("/")
            or type(self.start) is not date
            or type(self.end) is not date
            or self.end - self.start != timedelta(days=6)
            or self.expires.utcoffset() is None
        ):
            raise ValueError("Invalid Search Console DEV property binding")


@dataclass(frozen=True)
class Response:
    status_code: int
    payload: object = field(default=None, repr=False)


class Transport(Protocol):
    def __call__(
        self, *, url: str, body: Mapping[str, object], timeout: float
    ) -> Response: ...


def _endpoint(binding: SearchBinding) -> str:
    return API_ROOT + quote(binding.property_url, safe="") + "/searchAnalytics/query"


def _body(binding: SearchBinding) -> dict[str, object]:
    return {
        "startDate": binding.start.isoformat(), "endDate": binding.end.isoformat(),
        "type": "web", "dataState": "final", "aggregationType": "byProperty", "rowLimit": 1,
    }


def authorized_transport(binding: SearchBinding, token: str) -> Transport:
    """Construct a local transport after separate approval with a readonly access token."""
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", token):
        raise ValueError("Invalid access token")
    endpoint = _endpoint(binding)
    lock = Lock()
    used = False

    def post(*, url: str, body: Mapping[str, object], timeout: float) -> Response:
        nonlocal used
        if url != endpoint or timeout != TIMEOUT_SECONDS or body != _body(binding):
            raise ValueError("Unexpected Search Console request")
        with lock:
            if used:
                raise ValueError("Search Console request already consumed")
            used = True
        connection = HTTPSConnection("www.googleapis.com", timeout=timeout)
        try:
            connection.request(
                "POST", endpoint.removeprefix("https://www.googleapis.com"),
                body=json.dumps(dict(body)), headers={
                    "Authorization": "Bearer " + token, "Content-Type": "application/json",
                },
            )
            response = connection.getresponse()
            if response.status != 200:
                return Response(response.status)
            data = response.read(65_537)
            if len(data) > 65_536:
                return Response(200)
            return Response(200, json.loads(data))
        finally:
            connection.close()

    return post


@dataclass(frozen=True)
class Totals:
    clicks: int
    impressions: int
    ctr: float | None
    average_position: float | None


@dataclass(frozen=True)
class SearchReport:
    status: Status
    attempts: int
    totals: Totals | None = field(default=None, repr=False)


def _total(data: object) -> SearchReport:
    if not isinstance(data, dict):
        return SearchReport("invalid_response", 1)
    if data.get("responseAggregationType") not in (None, "byProperty"):
        return SearchReport("invalid_response", 1)
    rows = data.get("rows", [])
    if rows == []:
        return SearchReport("empty", 1)
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        return SearchReport("invalid_response", 1)
    row = rows[0]
    if row.get("keys") not in (None, []):
        return SearchReport("invalid_response", 1)
    values = []
    for name in ("clicks", "impressions", "ctr", "position"):
        value = row.get(name)
        if not isinstance(value, (float, int)) or isinstance(value, bool) or not math.isfinite(value) or value < 0:
            return SearchReport("invalid_response", 1)
        values.append(value)
    clicks, impressions, ctr, position = values
    if (
        not float(clicks).is_integer()
        or not float(impressions).is_integer()
        or ctr > 1
        or clicks > impressions
        or (impressions and (position < 1 or not math.isclose(ctr, clicks / impressions, abs_tol=1e-9)))
    ):
        return SearchReport("invalid_response", 1)
    return SearchReport(
        "complete", 1,
        Totals(int(clicks), int(impressions), float(ctr) if impressions else None, float(position) if impressions else None),
    )


class SearchConsoleTrial:
    """One finalized aggregate with a server-owned binding and a one-shot POST seam."""

    def __init__(
        self,
        binding: SearchBinding,
        transport: Transport,
        current_binding: Callable[[AdsScope], SearchBinding | None],
        clock: Callable[[], datetime],
    ) -> None:
        self._binding = binding
        self._transport = transport
        self._current_binding = current_binding
        self._clock = clock
        self._lock = Lock()
        self._used = False

    def _authorized(self, scope: AdsScope) -> bool:
        now = self._clock()
        return (
            scope == self._binding.scope
            and now < self._binding.expires
            and self._binding.end < now.astimezone(ZoneInfo("America/Los_Angeles")).date()
            and self._current_binding(scope) == self._binding
        )

    def report(self, scope: AdsScope) -> SearchReport:
        with self._lock:
            try:
                authorized = not self._used and self._authorized(scope)
            except Exception:
                authorized = False
            if not authorized:
                return SearchReport("denied", 0)
            self._used = True
        binding = self._binding
        try:
            response = self._transport(
                url=_endpoint(binding),
                body=_body(binding),
                timeout=TIMEOUT_SECONDS,
            )
            if not self._authorized(scope) or response.status_code in (401, 403):
                return SearchReport("denied", 1)
            if response.status_code == 429:
                return SearchReport("quota", 1)
            if response.status_code != 200:
                return SearchReport("unavailable", 1)
            return _total(response.payload)
        except TimeoutError:
            return SearchReport("timeout", 1)
        except Exception:
            return SearchReport("unavailable", 1)
