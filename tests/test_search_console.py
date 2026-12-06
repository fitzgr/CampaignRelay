from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from campaignrelay.ads_trial import AdsScope
from campaignrelay.search_console import Response, SearchBinding, SearchConsoleTrial

NOW = datetime(2026, 12, 6, 4, tzinfo=timezone.utc)
SCOPE = AdsScope("tenant", "brushbeats", "development")
URL = "https://dev.example.org/"
BINDING = SearchBinding(SCOPE, URL, URL, date(2026, 11, 25), date(2026, 12, 1), NOW + timedelta(minutes=5))


def reader(transport, bound=BINDING, current=None, clock=lambda: NOW):
    return SearchConsoleTrial(bound, transport, current or (lambda scope: bound), clock)


def row(**overrides):
    base = {"clicks": 4, "impressions": 100, "ctr": 0.04, "position": 7}
    return base | overrides


def test_exact_finalized_aggregate_and_one_call():
    transport = Mock(return_value=Response(200, {"rows": [row()], "responseAggregationType": "byProperty"}))
    trial = reader(transport)
    result = trial.report(SCOPE)
    assert result.status == "complete" and result.attempts == 1
    assert result.totals.clicks == 4 and result.totals.ctr == 0.04
    transport.assert_called_once_with(
        url="https://www.googleapis.com/webmasters/v3/sites/https%3A%2F%2Fdev.example.org%2F/searchAnalytics/query",
        body={"startDate": "2026-11-25", "endDate": "2026-12-01", "type": "web", "dataState": "final",
              "aggregationType": "byProperty", "rowLimit": 1},
        timeout=10,
    )
    assert trial.report(SCOPE).attempts == 0


@pytest.mark.parametrize("scope", [
    AdsScope("tenant", "brushbeats", "production"),
    AdsScope("another", "brushbeats", "development"),
    AdsScope("tenant", "another", "development"),
])
def test_wrong_scope_never_calls(scope):
    transport = Mock()
    assert reader(transport).report(scope).status == "denied"
    transport.assert_not_called()


@pytest.mark.parametrize("url", ["sc-domain:example.org", "https://user@dev.example.org/", "https://127.0.0.1/",
                                "https://dev.example.org/../", "https://dev.example.org/?"])
def test_wrong_property_or_unsafe_prefix_fails_closed(url):
    with pytest.raises(ValueError):
        replace(BINDING, property_url=url, approved_prefix=url)
    with pytest.raises(ValueError):
        replace(BINDING, property_url="https://other.example.org/")


def test_expired_current_day_or_revoked_is_denied():
    transport = Mock()
    pending = replace(BINDING, start=date(2026, 11, 29), end=date(2026, 12, 5))
    assert reader(transport, clock=lambda: BINDING.expires).report(SCOPE).attempts == 0
    assert reader(transport, current=lambda scope: None).report(SCOPE).attempts == 0
    assert reader(transport, bound=pending).report(SCOPE).attempts == 0
    transport.assert_not_called()


def test_binding_changed_during_request_withholds_report():
    transport = Mock(return_value=Response(200, {"rows": [row()]}))
    revoked = Mock(side_effect=[BINDING, None])
    result = reader(transport, current=revoked).report(SCOPE)
    assert (result.status, result.attempts, result.totals) == ("denied", 1, None)


@pytest.mark.parametrize(("response", "expected"), [
    (Response(200, {"rows": []}), "empty"),
    (Response(200, {"rows": [row(), row()]}), "invalid_response"),
    (Response(200, {"rows": [row(keys=["query"])]}), "invalid_response"),
    (Response(200, {"rows": [row(ctr=float("nan"))]}), "invalid_response"),
    (Response(200, {"rows": [row(ctr=0.3)]}), "invalid_response"),
    (Response(403, {"private": "provider message"}), "denied"),
    (Response(429), "quota"),
    (Response(503), "unavailable"),
])
def test_provider_states_are_sanitized(response, expected):
    transport = Mock(return_value=response)
    result = reader(transport).report(SCOPE)
    assert (result.status, result.attempts, result.totals) == (expected, 1, None)
    assert "private" not in repr(result)
    transport.assert_called_once()


def test_explicit_zero_and_timeout_remain_distinct():
    transport = Mock(return_value=Response(200, {"rows": [row(clicks=0, impressions=0, ctr=0, position=0)]}))
    result = reader(transport).report(SCOPE)
    assert result.totals.impressions == 0 and result.totals.ctr is None
    timeout = Mock(side_effect=TimeoutError("private"))
    assert reader(timeout).report(SCOPE).status == "timeout"
    timeout.assert_called_once()
def test_authorized_transport_uses_fixed_host_and_body_never_follows_redirect(monkeypatch):
    from campaignrelay import search_console

    connection = Mock()
    connection.getresponse.return_value.status = 302
    connection_factory = Mock(return_value=connection)
    monkeypatch.setattr(search_console, "HTTPSConnection", connection_factory)
    transport = search_console.authorized_transport(BINDING, "mock-access-token")
    url = search_console._endpoint(BINDING)
    body = search_console._body(BINDING)
    with pytest.raises(ValueError):
        transport(url=url, body=body | {"dimensions": ["query"]}, timeout=10)
    connection_factory.assert_not_called()
    result = reader(transport).report(SCOPE)
    assert result.status == "unavailable"
    with pytest.raises(ValueError):
        transport(url=url, body=body, timeout=10)
    connection_factory.assert_called_once_with("www.googleapis.com", timeout=10)
    connection.request.assert_called_once()
    connection.close.assert_called_once()
    connection.getresponse.return_value.read.assert_not_called()
