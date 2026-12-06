from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS
from unittest.mock import Mock

from google.api_core.exceptions import PermissionDenied, ResourceExhausted
import pytest

from campaignrelay.ads_reporting import AdsReportingTrial, ReportingBinding
from campaignrelay.ads_trial import AdsScope

NOW = datetime(2026, 12, 6, 1, tzinfo=timezone.utc)
SCOPE = AdsScope("tenant", "app", "development")
BINDING = ReportingBinding(
    SCOPE, "1234567890", "123", "CAD", "America/Toronto",
    date(2026, 11, 28), date(2026, 12, 4), NOW + timedelta(minutes=5),
)


def page(*rows, token=""):
    def pages():
        yield NS(results=rows, next_page_token=token)
        pytest.fail("Follow-up page requested")

    return NS(pages=pages())


def customer(**overrides):
    metadata = {
        "id": 1234567890, "test_account": False, "manager": False,
        "currency_code": "CAD", "time_zone": "America/Toronto",
    }
    return NS(customer=NS(**(metadata | overrides)))


def campaign(campaign_id=123, **overrides):
    metrics = {"impressions": 100, "clicks": 4, "cost_micros": 2_000_000, "conversions": 0.5}
    return NS(campaign=NS(id=campaign_id), metrics=NS(**(metrics | overrides)))


def trial(search, binding=BINDING, current=None, clock=lambda: NOW):
    return AdsReportingTrial(binding, search, current or (lambda scope: binding), clock)


def test_two_fixed_bounded_reads_and_ratios():
    search = Mock(side_effect=[page(customer()), page(campaign())])
    reader = trial(search)
    result = reader.report(SCOPE)
    assert (result.status, result.attempts) == ("complete", 2)
    assert result.totals.ctr == 0.04
    assert result.totals.average_cpc == 0.5
    assert result.totals.cost_per_conversion == 4.0
    queries = [call.kwargs.pop("query") for call in search.call_args_list]
    assert queries == [
        "SELECT customer.id, customer.test_account, customer.manager, customer.currency_code, "
        "customer.time_zone FROM customer LIMIT 1",
        "SELECT campaign.id, metrics.impressions, metrics.clicks, metrics.cost_micros, "
        "metrics.conversions FROM campaign WHERE campaign.id = 123 "
        "AND segments.date BETWEEN '2026-11-28' AND '2026-12-04' LIMIT 1",
    ]
    assert all(call.kwargs == dict(customer_id="1234567890", retry=None, timeout=10.0)
               for call in search.call_args_list)
    assert reader.report(SCOPE).status == "denied"
    assert search.call_count == 2


@pytest.mark.parametrize("scope", [
    AdsScope("tenant", "app", "production"),
    AdsScope("tenant", "another", "development"),
    AdsScope("another", "app", "development"),
])
def test_wrong_scope_never_calls_provider(scope):
    search = Mock()
    assert trial(search).report(scope).status == "denied"
    search.assert_not_called()


def test_expired_incomplete_or_revoked_never_calls_provider():
    search = Mock()
    assert trial(search, clock=lambda: BINDING.expires).report(SCOPE).status == "denied"
    assert trial(search, current=lambda scope: None).report(SCOPE).status == "denied"
    today_bound = replace(BINDING, start=BINDING.start + timedelta(days=1), end=BINDING.end + timedelta(days=1))
    assert trial(search, binding=today_bound).report(SCOPE).status == "denied"
    search.assert_not_called()


def test_revocation_during_request_withholds_result_and_stops():
    search = Mock(return_value=page(customer()))
    current = Mock(side_effect=[BINDING, None])
    report = trial(search, current=current).report(SCOPE)
    assert (report.status, report.attempts, report.totals) == ("denied", 1, None)
    search.assert_called_once()


@pytest.mark.parametrize("overrides", [
    {"manager": True}, {"test_account": True}, {"id": 9876543210}, {"currency_code": "USD"},
    {"time_zone": "UTC"},
])
def test_wrong_advertiser_metadata_stops_before_campaign(overrides):
    search = Mock(return_value=page(customer(**overrides)))
    assert trial(search).report(SCOPE).status == "unexpected_response"
    search.assert_called_once()


@pytest.mark.parametrize("make_page", [
    lambda: page(campaign(campaign_id=999)), lambda: page(campaign(), campaign()),
    lambda: page(campaign(), token="next"), lambda: page(campaign(conversions=float("nan"))),
])
def test_wrong_or_incomplete_rows_are_not_returned(make_page):
    search = Mock(side_effect=[page(customer()), make_page()])
    report = trial(search).report(SCOPE)
    assert (report.status, report.attempts, report.totals) == ("unexpected_response", 2, None)


def test_empty_and_explicit_zero_are_distinct():
    empty = trial(Mock(side_effect=[page(customer()), page()])).report(SCOPE)
    zero = trial(Mock(side_effect=[page(customer()), page(
        campaign(impressions=0, clicks=0, cost_micros=0, conversions=0)
    )])).report(SCOPE)
    assert empty.status == "empty" and empty.totals is None
    assert zero.status == "complete" and zero.totals.impressions == 0
    assert zero.totals.ctr is None and zero.totals.average_cpc is None and zero.totals.cost_per_conversion is None


@pytest.mark.parametrize(("error", "status"), [
    (ResourceExhausted("private"), "quota"), (TimeoutError("private"), "timeout"),
    (PermissionDenied("private"), "denied"), (RuntimeError("private"), "unavailable"),
])
def test_provider_failures_are_sanitized_and_not_retried(error, status):
    search = Mock(side_effect=error)
    report = trial(search).report(SCOPE)
    assert (report.status, report.attempts, report.totals) == (status, 1, None)
    assert "private" not in repr(report)
    search.assert_called_once()
