from datetime import datetime, timedelta, timezone
import importlib.util
import json
import os
from pathlib import Path
import stat

import pytest
from campaignrelay.ads_reporting import CampaignTotals, Report


@pytest.fixture
def configured_runner(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[1] / "scripts" / "run_ads_reporting_trial.py"
    spec = importlib.util.spec_from_file_location("stage_d_runner", source)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    monkeypatch.setattr(runner, "__file__", str(tmp_path / "scripts" / source.name))
    path = tmp_path / ".tokens" / "ads-stage-d" / "config.json"
    path.parent.mkdir(parents=True)
    sample = dict(
        reference_application="BrushBeats", project_id="campaignrelay-ads-reporting",
        reader="campaignrelay-ads-reader@campaignrelay-ads-reporting.iam.gserviceaccount.com",
        source_principal="operator@example.org", api_version="v26", tenant="demo",
        application="brushbeats-dev", environment="development", customer_id="1234567890",
        campaign_id="123", currency="CAD", time_zone="America/Toronto",
        start="2026-11-24", end="2026-11-30", expires="2027-01-01T00:00:00+00:00", execution_approved=False,
    )
    path.write_text(json.dumps(sample), encoding="utf-8")
    return runner, path, sample


def test_stage_d_runner_config_and_execution_gate(configured_runner):
    runner, path, _ = configured_runner
    config, binding = runner._configuration(path)
    assert binding.scope.environment == "development"
    with pytest.raises(ValueError, match="Approval"):
        runner._execute(path, config, binding, write_report=True)
    assert not path.with_name("attempted").exists()
    assert not path.with_name("report.json").exists()
    with pytest.raises(ValueError, match="ignored"):
        runner._configuration(path.parent / "elsewhere.json")


@pytest.mark.parametrize("overrides", [
    {"project_id": "campaignrelay-ads-reporting-trial"},
    {"reader": "campaignrelay-ads-reporting-reader@campaignrelay-ads-reporting.iam.gserviceaccount.com"},
    {"reader": "campaignrelay-ads-test-reader@campaignrelay-ads-reporting.iam.gserviceaccount.com"},
    {"reader": "campaignrelay-ads-reporting-reader@campaignrelay-ads-reporting-trial.iam.gserviceaccount.com"},
])
def test_stage_d_rejects_other_project_or_reader(configured_runner, overrides):
    runner, path, sample = configured_runner
    path.write_text(json.dumps(sample | overrides), encoding="utf-8")
    with pytest.raises(ValueError, match="approved shape"):
        runner._configuration(path)


def test_stage_d_unverified_time_zone_never_creates_binding(configured_runner):
    runner, path, sample = configured_runner
    path.write_text(json.dumps(sample | {"time_zone": None}), encoding="utf-8")
    with pytest.raises(runner.UnverifiedTimeZone):
        runner._configuration(path)
    assert not path.with_name("attempted").exists()


@pytest.mark.parametrize(("result", "expected"), [
    (Report("complete", 2, CampaignTotals(100, 4, 2_000_001, 0.5)),
     dict(impressions=100, clicks=4, cost_micros=2_000_001, spend="2.000001",
          conversions=0.5, ctr=0.04, cpc=0.50000025, cost_per_conversion=4.000002)),
    (Report("complete", 2, CampaignTotals(0, 0, 0, 0)),
     dict(impressions=0, clicks=0, cost_micros=0, spend="0.000000",
          conversions=0, ctr=None, cpc=None, cost_per_conversion=None)),
    (Report("empty", 2),
     dict.fromkeys(("impressions", "clicks", "cost_micros", "spend",
                    "conversions", "ctr", "cpc", "cost_per_conversion"))),
])
def test_opt_in_report_with_synthetic_totals(configured_runner, monkeypatch, result, expected):
    runner, path, sample = configured_runner
    now = datetime.now(timezone.utc)
    path.write_text(json.dumps(sample | {
        "execution_approved": True, "expires": (now + timedelta(minutes=5)).isoformat(),
        "start": (now.date() - timedelta(days=10)).isoformat(),
        "end": (now.date() - timedelta(days=4)).isoformat(),
    }), encoding="utf-8")
    config, binding = runner._configuration(path)

    def synthetic_run(_path, _config, _binding, output):
        if output is not None:
            json.dump(runner._report_data(result, binding, now), output)
        return 0

    monkeypatch.setattr(runner, "_run_trial", synthetic_run)
    assert runner._execute(path, config, binding) == 0
    report_path = path.with_name("report.json")
    assert not report_path.exists()
    assert runner._execute(path, config, binding, write_report=True) == 0
    receipt = json.loads(report_path.read_text(encoding="utf-8"))
    assert receipt["metrics"] == expected
    assert receipt["status"] == result.status
    assert receipt["currency"] == "CAD"
    assert receipt["period"] == {"start": config["start"], "end": config["end"],
                                 "time_zone": "America/Toronto", "inclusive": True}
    assert receipt["provenance"]["project_id"] == "campaignrelay-ads-reporting"
    assert receipt["provenance"]["retrieved_at_utc"] == now.isoformat()
    assert "source_principal" not in report_path.read_text(encoding="utf-8")
    if os.name != "nt":
        assert stat.S_IMODE(report_path.stat().st_mode) == 0o600
    with pytest.raises(FileExistsError):
        runner._execute(path, config, binding, write_report=True)


def test_private_report_discards_empty_or_failed_output(configured_runner):
    runner, path, _ = configured_runner
    with runner._private_report(path):
        pass
    assert not path.with_name("report.json").exists()
    with pytest.raises(OSError, match="synthetic"):
        with runner._private_report(path) as output:
            output.write("partial")
            raise OSError("synthetic failure")
    assert not path.with_name("report.json").exists()
