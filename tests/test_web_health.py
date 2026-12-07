from copy import deepcopy
from datetime import datetime, timedelta, timezone
import importlib.util
from io import StringIO
import json
from pathlib import Path
import sys
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest

from campaignrelay import web_health

KEY = "synthetic_fixture_key_for_tests_only"
URL = web_health.TARGET


def lab():
    return {
        "requestedUrl": URL, "finalDisplayedUrl": URL, "lighthouseVersion": "13.0.0",
        "configSettings": {"formFactor": "mobile"}, "fetchTime": "2026-12-06T10:00:00Z",
        "categories": {name: {"score": 0.85} for name in web_health.CATEGORIES},
        "audits": {
            "largest-contentful-paint": {"score": 0.6, "numericValue": 3120, "numericUnit": "millisecond"},
            "cumulative-layout-shift": {"score": 1, "numericValue": 0, "numericUnit": "unitless"},
        },
    }


def field():
    return {"record": {
        "key": {"url": URL, "formFactor": "PHONE"},
        "collectionPeriod": {"firstDate": {"year": 2026, "month": 11, "day": 8},
                             "lastDate": {"year": 2026, "month": 12, "day": 5}},
        "metrics": {"largest_contentful_paint": {"percentiles": {"p75": 4200}},
                    "interaction_to_next_paint": {"percentiles": {"p75": 250}},
                    "cumulative_layout_shift": {"percentiles": {"p75": "0.00"}}},
    }}


def test_pagespeed_uses_lab_only_and_preserves_local_lighthouse():
    transport = Mock(return_value=(200, {"lighthouseResult": lab(), "loadingExperience": {"ignored": 123}}))
    response = web_health.read_evidence("pagespeed", "mobile", KEY, transport=transport)
    host, path, method, key, body, timeout = transport.call_args.args
    assert (host, method, key, body, timeout) == ("pagespeedonline.googleapis.com", "GET", KEY, None, 90)
    parsed = urlsplit(path)
    assert parsed.path == "/pagespeedonline/v5/runPagespeed"
    assert parse_qs(parsed.query) == {"url": [URL], "strategy": ["mobile"],
                                      "category": list(web_health.CATEGORIES)}
    assert response.status == "ok" and response.evidence is not None
    assert response.evidence.kind == "lab" and response.evidence.coverage == "partial"
    assert response.evidence.metrics == {"lcp_ms": 3120, "cls": 0}
    assert response.evidence.measured_at == "2026-12-06T10:00:00Z"
    assert response.evidence.period is None and response.evidence.percentile is None
    assert web_health.normalize_lab(lab(), URL, "mobile").source == "local_lighthouse"


def test_crux_is_url_and_device_specific_and_prioritizes_field_evidence():
    transport = Mock(return_value=(200, field()))
    response = web_health.read_evidence("crux", "mobile", KEY, transport=transport)
    host, path, method, key, body, timeout = transport.call_args.args
    assert (host, path, method, key, timeout) == ("chromeuxreport.googleapis.com",
                                                "/v1/records:queryRecord", "POST", KEY, 10)
    assert json.loads(body) == {"url": URL, "formFactor": "PHONE",
                               "metrics": list(web_health.FIELD_METRICS.values())}
    assert response.evidence is not None and response.evidence.coverage == "complete"
    assert response.evidence.metrics == {"lcp_ms": 4200, "inp_ms": 250, "cls": 0}
    assert response.evidence.period == ("2026-11-08", "2026-12-05")
    assert response.evidence.percentile == 75
    actions = web_health.recommendations(web_health.normalize_lab(lab(), URL, "mobile"), response.evidence)
    assert [item.priority for item in actions] == ["high", "medium", "low"]
    assert all(item.developer_prompt for item in actions)


def test_no_coverage_is_distinct_from_provider_failures_and_zero():
    no_data = {"error": {"code": 404, "status": "NOT_FOUND", "message": "chrome ux report data not found"}}
    for status, payload, expected in [(404, no_data, "no_data"), (404, {}, "failed"),
                                      (403, {}, "denied"), (429, {}, "quota"), (302, {}, "failed")]:
        transport = Mock(return_value=(status, payload))
        response = web_health.read_evidence("crux", "desktop", KEY, transport=transport)
        transport.assert_called_once()
        assert response.status == expected
        if response.evidence is not None:
            assert expected == "no_data" and response.evidence.coverage == "unavailable"
            assert response.evidence.metrics == {} and response.evidence.period is None
            assert web_health.recommendations(response.evidence) == ()


def test_reject_redirected_lab_wrong_device_origin_and_bad_period():
    altered_lab = lab() | {"finalDisplayedUrl": "https://www.brushbeats.ca/"}
    assert web_health.read_evidence(
        "pagespeed", "mobile", KEY, transport=Mock(return_value=(200, {"lighthouseResult": altered_lab})),
    ).status == "invalid"
    wrong_origin = deepcopy(field())
    wrong_origin["record"]["key"] = {"origin": "https://brushbeats.ca", "formFactor": "PHONE"}
    wrong_period = deepcopy(field())
    wrong_period["record"]["collectionPeriod"]["firstDate"]["day"] = 9
    for device, payload in [("desktop", field()), ("mobile", wrong_origin), ("mobile", wrong_period)]:
        assert web_health.read_evidence(
            "crux", device, KEY, transport=Mock(return_value=(200, payload)),
        ).status == "invalid"


def test_transport_uses_header_and_never_follows_redirect(monkeypatch):
    connection = Mock()
    connection.getresponse.return_value.status = 302
    constructor = Mock(return_value=connection)
    monkeypatch.setattr(web_health, "HTTPSConnection", constructor)
    result = web_health.read_evidence("pagespeed", "mobile", KEY)
    assert result.status == "failed" and result.http_status == 302
    constructor.assert_called_once()
    connection.request.assert_called_once()
    assert connection.request.call_args.args[-1]["X-Goog-Api-Key"] == KEY
    assert KEY not in connection.request.call_args.args[1]
    connection.close.assert_called_once()
    with pytest.raises(ValueError):
        web_health.read_evidence("crux", "mobile", "invalid\nkey")


def test_runner_has_offline_default_and_claims_only_one_approved_slot(tmp_path, monkeypatch, capsys):
    script = Path(__file__).resolve().parents[1] / "scripts" / "run_web_health_trial.py"
    spec = importlib.util.spec_from_file_location("web_health_runner", script)
    assert spec is not None and spec.loader is not None
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    reader = Mock(return_value=web_health.Outcome("denied", 403))
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.setattr(runner, "read_evidence", reader)
    monkeypatch.setattr(sys, "argv", ["runner", "crux", "mobile"])
    assert runner.main() == 0
    monkeypatch.setattr(sys, "argv", ["runner", "crux", "mobile", "--execute"])
    assert runner.main() == 2
    folder = tmp_path / ".tokens" / "web-health"
    folder.mkdir(parents=True)
    expiry = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    (folder / "approval.json").write_text(json.dumps({
        "target": URL, "execution_approved": True, "expires": expiry, "slots": ["crux-mobile"],
    }), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["runner", "crux", "desktop", "--execute"])
    assert runner.main() == 2
    reader.assert_not_called()
    monkeypatch.setattr(sys, "stdin", StringIO(f"{KEY}\n{KEY}\n"))
    monkeypatch.setattr(sys, "argv", ["runner", "crux", "mobile", "--execute"])
    assert runner.main() == 1
    assert runner.main() == 2
    reader.assert_called_once_with("crux", "mobile", KEY)
    assert (folder / "crux-mobile.attempted").is_file()
    assert KEY not in capsys.readouterr().out
