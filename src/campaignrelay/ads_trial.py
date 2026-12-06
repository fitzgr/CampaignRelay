"""One-shot Google Ads test-account probe. No client initialization or application route."""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Literal, Protocol

from google.api_core.exceptions import DeadlineExceeded

API_VERSION = "v26"
TIMEOUT_SECONDS = 10.0
QUERY = "SELECT customer.id, customer.test_account, customer.manager FROM customer LIMIT 1"


class AdsProbeDenied(ValueError):
    """Local scope, approval, or request-budget rejection."""


@dataclass(frozen=True)
class AdsScope:
    tenant: str
    application: str
    environment: str


@dataclass(frozen=True)
class AdsTrialBinding:
    scope: AdsScope
    customer_id: str = field(repr=False)
    approved_until: datetime

    def __post_init__(self) -> None:
        if self.scope.environment != "development" or not (
            self.scope.tenant.strip() and self.scope.application.strip()
        ):
            raise ValueError("A development application scope is required")
        if not re.fullmatch(r"[0-9]{10}", self.customer_id):
            raise ValueError("Invalid test customer configuration")
        if self.approved_until.utcoffset() is None:
            raise ValueError("Approval expiration must include a timezone")


class CustomerRow(Protocol):
    @property
    def id(self) -> int: ...

    @property
    def test_account(self) -> bool: ...

    @property
    def manager(self) -> bool: ...


class SearchRow(Protocol):
    @property
    def customer(self) -> CustomerRow: ...


class SearchPage(Protocol):
    @property
    def results(self) -> Iterable[SearchRow]: ...

    @property
    def next_page_token(self) -> str: ...


class SearchPager(Protocol):
    @property
    def pages(self) -> Iterable[SearchPage]: ...


class AdsSearch(Protocol):
    def __call__(
        self, *, customer_id: str, query: str, retry: None, timeout: float
    ) -> SearchPager: ...


ProbeResult = Literal["verified_test_advertiser", "unexpected_response", "timeout", "unavailable"]


class AdsTestAccountProbe:
    """Use an injected Search method on a direct-access, isolated test client.

    The caller owns identity verification, operator approval and private binding.
    Reuse one instance for the single trial and never expose it as a browser route.
    """

    def __init__(
        self,
        binding: AdsTrialBinding,
        search: AdsSearch,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._binding = binding
        self._search = search
        self._clock = clock
        self._used = False
        self._lock = Lock()

    def verify(self, authorized_scope: AdsScope) -> ProbeResult:
        with self._lock:
            if authorized_scope != self._binding.scope:
                raise AdsProbeDenied("Ads application scope denied")
            if self._clock() >= self._binding.approved_until:
                raise AdsProbeDenied("Ads trial approval expired")
            if self._used:
                raise AdsProbeDenied("Ads trial request budget exhausted")
            self._used = True

        try:
            pager = self._search(
                customer_id=self._binding.customer_id, query=QUERY, retry=None, timeout=TIMEOUT_SECONDS
            )
            # Iterating the pager beyond this first page could trigger another RPC.
            page = next(iter(pager.pages), None)
            if page is None or page.next_page_token:
                return "unexpected_response"
            rows = iter(page.results)
            row = next(rows, None)
            if row is None or next(rows, None) is not None:
                return "unexpected_response"
            customer = row.customer
            if (
                type(customer.id) is int
                and str(customer.id) == self._binding.customer_id
                and customer.test_account is True
                and customer.manager is False
            ):
                return "verified_test_advertiser"
            return "unexpected_response"
        except (TimeoutError, DeadlineExceeded):
            return "timeout"
        except Exception:
            # SDK failures can carry request identifiers, query text and provider payloads.
            return "unavailable"
