"""Summarize an existing Lighthouse artifact. This script makes no requests."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from campaignrelay.site_health import summarize_lighthouse  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--url", required=True)
    parser.add_argument("--device", choices=("mobile", "desktop"), required=True)
    parser.add_argument("--local-fixture", action="store_true")
    args = parser.parse_args()
    try:
        if args.artifact.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("Artifact too large")
        result = summarize_lighthouse(
            json.loads(args.artifact.read_text(encoding="utf-8-sig")),
            args.url, args.device, local_fixture=args.local_fixture,
        )
    except (ValueError, OSError):
        print("Audit could not be verified against the intended URL and device.", file=sys.stderr)
        return 2
    print(json.dumps(asdict(result), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
