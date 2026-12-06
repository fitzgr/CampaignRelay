import importlib.util
import json
from pathlib import Path

import pytest


def test_stage_d_runner_config_and_execution_gate(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[1] / "scripts" / "run_ads_reporting_trial.py"
    spec = importlib.util.spec_from_file_location("stage_d_runner", source)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    monkeypatch.setattr(runner, "__file__", str(tmp_path / "scripts" / source.name))
    path = tmp_path / ".tokens" / "ads-stage-d" / "config.json"
    path.parent.mkdir(parents=True)
    sample = dict(
        reference_application="BrushBeats", project_id="campaignrelay-ads-reporting-trial",
        reader="campaignrelay-ads-reporting-reader@campaignrelay-ads-reporting-trial.iam.gserviceaccount.com",
        source_principal="operator@example.org", api_version="v26", tenant="demo",
        application="brushbeats-dev", environment="development", customer_id="1234567890",
        campaign_id="123", currency="CAD", time_zone="America/Toronto",
        start="2026-11-24", end="2026-11-30", expires="2027-01-01T00:00:00+00:00", execution_approved=False,
    )
    path.write_text(json.dumps(sample))
    config, binding = runner._configuration(path)
    assert binding.scope.environment == "development"
    with pytest.raises(ValueError, match="Approval"):
        runner._execute(path, config, binding)
    assert not path.with_name("attempted").exists()
    with pytest.raises(ValueError, match="ignored"):
        runner._configuration(tmp_path / "elsewhere.json")
