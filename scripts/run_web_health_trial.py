"""One operator-approved PageSpeed or CrUX connectivity request."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from campaignrelay.web_health import TARGET, read_evidence, recommendations  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=("pagespeed", "crux"))
    parser.add_argument("device", choices=("mobile", "desktop"))
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    slot = f"{args.provider}-{args.device}"
    if not args.execute:
        print(f"Offline scope verified: {slot}, {TARGET}. No request made.")
        return 0
    try:
        folder = ROOT / ".tokens" / "web-health"
        approval = folder / "approval.json"
        output = folder / f"{slot}.json"
        if approval.resolve() != approval or output.resolve() != output or output.exists():
            raise ValueError("Unexpected trial storage")
        snapshot = approval.read_bytes()
        config = json.loads(snapshot)
        expires = datetime.fromisoformat(config["expires"])
        now = datetime.now(timezone.utc)
        if (config.get("execution_approved") is not True or config.get("target") != TARGET
                or not isinstance(config.get("slots"), list) or slot not in config["slots"]
                or not now < expires <= now + timedelta(minutes=15)):
            raise ValueError("Approval missing or expired")
        key = sys.stdin.readline(256).strip()
        with (folder / f"{slot}.attempted").open("x", encoding="utf-8") as marker:
            marker.write("Website Health trial slot consumed.\n")
        if approval.read_bytes() != snapshot or datetime.now(timezone.utc) >= expires:
            raise ValueError("Approval changed")
        start = perf_counter()
        result = read_evidence(args.provider, args.device, key)
        del key
        elapsed = round((perf_counter() - start) * 1000, 1)
        if approval.read_bytes() != snapshot or datetime.now(timezone.utc) >= expires:
            print(json.dumps({"slot": slot, "status": "approval_ended", "elapsed_ms": elapsed, "attempts": 1}))
            return 1
        if result.evidence is not None:
            report = {"evidence": asdict(result.evidence),
                      "recommendations": [asdict(item) for item in recommendations(result.evidence)]}
            with output.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, indent=2, allow_nan=False)
        print(json.dumps({"slot": slot, "status": result.status, "http_status": result.http_status,
                          "coverage": result.evidence.coverage if result.evidence else None,
                          "elapsed_ms": elapsed, "attempts": 1}))
        return 0 if result.status in ("ok", "no_data") else 1
    except (KeyError, OSError, TypeError, ValueError):
        print("Website Health stopped at a local trial precondition.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
