from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

from campaignrelay.private_discoverability import compare_captures, load_capture
from campaignrelay.private_evidence import assess, import_artifact
from campaignrelay.private_evidence_files import parse_document, read_private

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import private_discoverability as workflow
import run_discoverability_pilot as pilot
import discoverability_runtime as runtime

NOW = datetime(2026, 12, 10, 18, tzinfo=timezone.utc)


def report(slot, *, followup=False):
    grant = pilot.approval_template(slot, "a" * 40)
    grant["intentional_denial_paths"] = []
    grant["intent"]["agent_access"] = "allow"
    when = NOW - timedelta(minutes=2 if followup else 3)
    capture = {"slot": slot, "dispatches": list(runtime.PATHS), "stop": None, "responses": {}}
    for path in runtime.PATHS:
        row = runtime.fixture(slot, path) | {"receivedAt": when.isoformat()}
        if path == "/sitemap.xml":
            row.update(status=200, type="application/xml", body=(
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'
                + grant["origin"] + "/</loc></url></urlset>"
            ))
        if path == "/.well-known/ard.json":
            row.update(status=404 if followup else 200, type="text/html",
                       body="" if followup else "<!doctype html><html></html>")
        if slot == "prod" and path == "/robots.txt":
            row["body"] = "User-agent: *\nAllow: /"
        capture["responses"][path] = row
    return {
        "schema_version": 1, "revision": grant["revision"], "origin": grant["origin"],
        "created_at": when.isoformat(), "retain_until": (when + timedelta(days=30)).isoformat(),
        "intent": grant["intent"], "intentional_denial_paths": [], "capture": capture,
        "growth_advisor": pilot.assess_capture(capture, grant, offline=False),
    }


def encoded(value):
    return json.dumps(value).encode()


def test_stage_requires_approval_and_import_retains_receipts_and_private_scope(tmp_path):
    root = tmp_path / "advisor"
    dev = report("dev")
    raw = encoded(dev)
    destination = {"tenant": "fixture-tenant", "application": "fixture-app", "environment": "development"}
    workflow.stage(raw, root, NOW, destination_scope=destination)
    artifact = root / "inbox" / "discoverability-dev.json"
    approval_path = root / "approvals" / artifact.name
    draft = parse_document(read_private(approval_path))
    assert draft["approved"] is False
    assert draft["sha256"] == sha256(raw).hexdigest()
    assert draft["retain_until"] == dev["retain_until"]
    assert draft["capture_scope"] == dev["growth_advisor"]["scope"]
    assert read_private(artifact) == raw
    with pytest.raises(ValueError, match="approval"):
        import_artifact(root, artifact.name, "fixture-tenant", "fixture-app", NOW)
    approved = draft | {"approved": True, "expires": (NOW + timedelta(minutes=5)).isoformat()}
    pilot.write_private(approval_path, approved)
    with pytest.raises(ValueError, match="mismatched"):
        import_artifact(root, artifact.name, "other", "fixture-app", NOW)
    original_prod = encoded(report("prod"))
    forged_draft = approved | {"sha256": sha256(original_prod).hexdigest()}
    artifact.write_bytes(original_prod)
    pilot.write_private(approval_path, forged_draft)
    with pytest.raises(ValueError, match="provenance"):
        import_artifact(root, artifact.name, "fixture-tenant", "fixture-app", NOW)
    artifact.write_bytes(raw)
    pilot.write_private(approval_path, approved | {"retain_until": (NOW + timedelta(days=30)).isoformat()})
    with pytest.raises(ValueError, match="retention"):
        import_artifact(root, artifact.name, "fixture-tenant", "fixture-app", NOW)
    pilot.write_private(approval_path, approved)
    digest = import_artifact(root, artifact.name, "fixture-tenant", "fixture-app", NOW)
    assess(root, "fixture-tenant", "fixture-app", NOW)
    result = parse_document(read_private(root / "assessment.json"))
    record, = result["evidence"]
    assert record["scope"]["environment"] == "development"
    assert record["scope"] == destination and record["capture_scope"] == draft["capture_scope"]
    assert record["fingerprint"] == digest == draft["sha256"]
    assert record["retrieved_at"] == dev["capture"]["responses"]["/"]["receivedAt"]
    assert record["source_retain_until"] == draft["retain_until"]
    assert record["checks"]["sitemap-0"]["status"] == "intentionally_blocked"
    assert any(item.get("evidence_finding_id") == "ard" for item in result["recommendations"])
    assert all("body" not in item for item in record["receipts"])


def test_compare_environments_and_hash_bound_followup():
    dev = load_capture(encoded(report("dev")), "dev", NOW)
    prod = load_capture(encoded(report("prod")), "prod", NOW)
    result = compare_captures(dev, prod)
    findings = {item["finding_id"]: item for item in result["findings"]}
    assert result["mode"] == "environment_comparison"
    assert findings["traditional"]["before_intent"] == "block"
    assert findings["traditional"]["after_intent"] == "allow"
    assert findings["ard"]["change"] == "shared_failure"
    assert findings["training"]["after"] == "failed"
    assert result["retain_until"] == dev["source_retain_until"]
    next_report = report("dev", followup=True)
    unbound = load_capture(encoded(next_report), "dev", NOW)
    with pytest.raises(ValueError, match="bind"):
        compare_captures(dev, unbound)
    next_report["baseline_sha256"] = dev["fingerprint"]
    followup = load_capture(encoded(next_report), "dev", NOW)
    changes = compare_captures(dev, followup)
    assert changes["mode"] == "regression"
    assert next(row for row in changes["findings"] if row["finding_id"] == "ard")["change"] == "resolved"


def test_capture_rejects_relabelled_receipts_and_expired_artifacts():
    raw = report("dev")
    with pytest.raises(ValueError, match="retention"):
        load_capture(encoded(raw), "dev", NOW + timedelta(days=30))
    raw["capture"]["responses"]["/"]["receivedAt"] = (NOW + timedelta(minutes=1)).isoformat()
    with pytest.raises(ValueError, match="receipt"):
        load_capture(encoded(raw), "dev", NOW)


def test_regression_prepare_preserves_baseline_and_uses_independent_gate(tmp_path, monkeypatch):
    store = tmp_path / "pilot"
    original = store / "dev"
    pilot.private_directory(store)
    pilot.private_directory(original)
    raw = report("dev")
    pilot.write_private(original / "report.json", raw)
    pilot.write_private(original / "attempted.json", {"slot": "dev", "claimed_at": raw["created_at"]})
    saved = read_private(original / "report.json")
    marker = read_private(original / "attempted.json")
    monkeypatch.setattr(pilot, "STORE", store)
    monkeypatch.setattr(pilot, "now", lambda: NOW)
    monkeypatch.setattr(pilot, "revision", lambda: "b" * 40)
    monkeypatch.setattr(sys, "argv", ["pilot", "prepare", "dev", "--regression", "r-fixture"])
    assert pilot.main() == 0
    folder = store / "regression" / "r-fixture" / "dev"
    grant = parse_document(read_private(folder / "approval.json"))
    assert grant["baseline_sha256"] == sha256(saved).hexdigest()
    assert grant["approved"] is False
    assert not (folder / "attempted.json").exists()
    assert read_private(original / "report.json") == saved
    assert read_private(original / "attempted.json") == marker
    pilot.write_private(folder / "fixture-passed.json", {"revision": "b" * 40, "slot": "dev"})
    monkeypatch.setattr(pilot, "clean_revision", lambda: "b" * 40)
    monkeypatch.setattr(pilot, "capture_container", lambda *_args, **_kwargs: pytest.fail("Unapproved regression dispatched"))
    monkeypatch.setattr(sys, "argv", ["pilot", "execute", "dev", "--regression", "r-fixture", "--execute-approved"])
    assert pilot.main() == 2
    assert not (folder / "attempted.json").exists()


def test_image_fallback_requires_exact_cached_repository_digest(monkeypatch):
    repository, digest = pilot.IMAGE.split("@")
    calls = []

    def local_lookup(*args):
        calls.append(args)
        if args[3] == pilot.IMAGE:
            raise subprocess.CalledProcessError(1, args)
        if args[3] == digest:
            return digest.encode()
        return f"{repository} {digest} {digest}".encode()

    monkeypatch.setattr(pilot, "run", local_lookup)
    assert pilot.cached_image() == digest
    assert all("pull" not in args for args in calls)
