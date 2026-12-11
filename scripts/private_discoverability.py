"""Stage a disabled DEV import or save an owner-only pilot comparison."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

from run_discoverability_pilot import ROOT, STORE, now, regression_baseline, regression_id, write_private

from campaignrelay.private_discoverability import ADAPTER, compare_captures, load_capture
from campaignrelay.private_evidence import development_scope
from campaignrelay.private_evidence_files import initialize, parse_document, private_permissions, read_private


def _protected(path: Path) -> bytes:
    private_permissions(STORE)
    private_permissions(STORE / path.relative_to(STORE).parts[0])
    private_permissions(path.parent)
    return read_private(path)


def stage(raw: bytes, root: Path, current, *, destination_scope=None) -> None:
    record = load_capture(raw, "dev", current)
    scope = record["scope"] if destination_scope is None else destination_scope
    if scope != development_scope(scope["tenant"], scope["application"]):
        raise ValueError("Only the development assessment can receive an import draft")
    initialize(root)
    name = "discoverability-dev.json"
    target = root / "inbox" / name
    approval = root / "approvals" / name
    if approval.exists():
        raise ValueError("Draft approval already exists")
    if not target.exists():
        with os.fdopen(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as writer:
            private_permissions(target, create=True)
            writer.write(raw)
    if read_private(target) != raw:
        raise ValueError("Staged report does not match the captured bytes")
    write_private(approval, {"schema_version": 1, "approved": False, "artifact": name,
                            "sha256": record["fingerprint"], "scope": scope, "capture_scope": record["scope"],
                            "adapter": ADAPTER,
                            "binding": record["binding"], "period": record["period"],
                            "expires": current.isoformat(), "retain_until": record["source_retain_until"]},
                  exclusive=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest="command", required=True)
    stage_command = command.add_parser("stage-dev")
    stage_command.add_argument("--existing-assessment", action="store_true")
    command.add_parser("compare-environments")
    regression = command.add_parser("compare-regression")
    regression.add_argument("slot", choices=("dev", "prod"))
    regression.add_argument("run", type=regression_id)
    args = parser.parse_args()
    current = now()
    try:
        if args.command == "stage-dev":
            advisor = ROOT / ".tokens" / "growth-advisor-private"
            raw = _protected(STORE / "dev" / "report.json")
            regression_baseline("dev", current, raw=raw)
            destination_scope = None
            if args.existing_assessment:
                private_permissions(advisor)
                destination_scope = parse_document(read_private(advisor / "assessment.json"))["scope"]
            stage(raw, advisor, current, destination_scope=destination_scope)
            print("Protected DEV report staged with a disabled import approval.")
        else:
            if args.command == "compare-environments":
                before_slot, after_slot = "dev", "prod"
                destination = STORE / "comparison.json"
                after_path = STORE / after_slot / "report.json"
            else:
                before_slot = after_slot = args.slot
                directory = STORE / "regression" / args.run / args.slot
                private_permissions(directory.parent)
                destination = directory / "comparison.json"
                after_path = directory / "report.json"
            before = load_capture(_protected(STORE / before_slot / "report.json"), before_slot, current)
            after = load_capture(_protected(after_path), after_slot, current)
            if destination.exists():
                read_private(destination)
            write_private(destination, compare_captures(before, after))
            print("Protected comparison saved with the earlier source deadline.")
    except (KeyError, IndexError, AttributeError, OSError, TypeError, ValueError, subprocess.SubprocessError):
        print("Private discoverability command stopped. Check local scope, storage and retention.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
