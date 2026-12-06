from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from google.api_core.exceptions import DeadlineExceeded

from campaignrelay.ads_trial import (
    QUERY,
    TIMEOUT_SECONDS,
    AdsProbeDenied,
    AdsScope,
    AdsTestAccountProbe,
    AdsTrialBinding,
)

NOW = datetime(2026, 12, 5, tzinfo=timezone.utc)
SCOPE = AdsScope("trial-tenant", "trial-app", "development")
CUSTOMER = "1234567890"


def binding() -> AdsTrialBinding:
    return AdsTrialBinding(SCOPE, CUSTOMER, NOW + timedelta(minutes=15))


def row(customer: int = int(CUSTOMER), test: bool = True, manager: bool = False) -> SimpleNamespace:
    return SimpleNamespace(customer=SimpleNamespace(id=customer, test_account=test, manager=manager))


def pager(*rows: SimpleNamespace, token: str = "") -> SimpleNamespace:
    def pages():
        yield SimpleNamespace(results=rows, next_page_token=token)
        pytest.fail("The adapter tried to read another page")

    return SimpleNamespace(pages=pages())


def test_one_direct_bounded_read_returns_only_a_status() -> None:
    search = Mock(return_value=pager(row()))
    probe = AdsTestAccountProbe(binding(), search, lambda: NOW)
    assert probe.verify(SCOPE) == "verified_test_advertiser"
    search.assert_called_once_with(customer_id=CUSTOMER, query=QUERY, retry=None, timeout=TIMEOUT_SECONDS)
    assert QUERY == "SELECT customer.id, customer.test_account, customer.manager FROM customer LIMIT 1"
    with pytest.raises(AdsProbeDenied, match="budget exhausted"):
        probe.verify(SCOPE)


@pytest.mark.parametrize("scope", [
    AdsScope("other", "trial-app", "development"),
    AdsScope("trial-tenant", "other", "development"),
    AdsScope("trial-tenant", "trial-app", "production"),
])
def test_scope_denied_without_a_provider_request(scope: AdsScope) -> None:
    search = Mock()
    with pytest.raises(AdsProbeDenied, match="scope denied"):
        AdsTestAccountProbe(binding(), search, lambda: NOW).verify(scope)
    search.assert_not_called()


def test_expiry_denied_without_a_provider_request() -> None:
    search = Mock()
    approved = binding()
    with pytest.raises(AdsProbeDenied, match="expired"):
        AdsTestAccountProbe(approved, search, lambda: approved.approved_until).verify(SCOPE)
    search.assert_not_called()


@pytest.mark.parametrize("response", [
    pager(),
    pager(row(test=False)),
    pager(row(manager=True)),
    pager(row(customer=9876543210)),
    pager(row(), row()),
    pager(row(), token="do-not-use"),
    SimpleNamespace(pages=[]),
    SimpleNamespace(),
])
def test_unexpected_responses_fail_closed_without_reading_another_page(response: SimpleNamespace) -> None:
    search = Mock(return_value=response)
    probe = AdsTestAccountProbe(binding(), search, lambda: NOW)
    assert probe.verify(SCOPE) in {"unexpected_response", "unavailable"}
    search.assert_called_once()


@pytest.mark.parametrize(("error", "status"), [
    (TimeoutError("sensitive"), "timeout"),
    (DeadlineExceeded("sensitive"), "timeout"),
    (RuntimeError("sensitive customer and request metadata"), "unavailable"),
])
def test_provider_failures_are_sanitized_and_consume_the_budget(error: Exception, status: str) -> None:
    search = Mock(side_effect=error)
    probe = AdsTestAccountProbe(binding(), search, lambda: NOW)
    assert probe.verify(SCOPE) == status
    with pytest.raises(AdsProbeDenied, match="budget exhausted"):
        probe.verify(SCOPE)
    search.assert_called_once()


def test_binding_rejects_invalid_configuration_without_echoing_identifiers() -> None:
    with pytest.raises(ValueError, match="development"):
        AdsTrialBinding(AdsScope("tenant", "app", "production"), CUSTOMER, NOW)
    with pytest.raises(ValueError, match="Invalid test customer"):
        AdsTrialBinding(SCOPE, "invalid", NOW)
    with pytest.raises(ValueError, match="timezone"):
        AdsTrialBinding(SCOPE, CUSTOMER, NOW.replace(tzinfo=None))
    assert CUSTOMER not in repr(binding())
