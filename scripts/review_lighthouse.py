"""Summarize an existing Lighthouse artifact. This script makes no requests."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from campaignrelay.site_health import summarize_lighthouse  # noqa: E402
from campaignrelay.web_health import normalize_lab, recommendations  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--url", required=True)
    parser.add_argument("--device", choices=("mobile", "desktop"), required=True)
    parser.add_argument("--local-fixture", action="store_true")
    parser.add_argument("--normalized", action="store_true", help="Output Phase 2 evidence and priorities")
    args = parser.parse_args()
    try:
        if args.artifact.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("Artifact too large")
        artifact = json.loads(args.artifact.read_text(encoding="utf-8-sig"))
        if args.normalized:
            evidence = normalize_lab(artifact, args.url, args.device, local_fixture=args.local_fixture)
            result = {"evidence": asdict(evidence),
                      "recommendations": [asdict(item) for item in recommendations(evidence)]}
        else:
            result = asdict(summarize_lighthouse(
                artifact, args.url, args.device, local_fixture=args.local_fixture,
            ))
    except (ValueError, OSError):
        print("Audit could not be verified against the intended URL and device.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
