"""Build the static artifact and, for a container, independent backend metadata."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from campaignrelay.build_info import build_header, history, history_page, source_build  # noqa: E402

START, END = "<!-- BUILD HEADER START -->", "<!-- BUILD HEADER END -->"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=("local", "cloudflare", "github", "pilot"))
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--require-verified", action="store_true")
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    info = source_build(ROOT, args.target)
    if args.require_verified and any(info[key] == "UNKNOWN" for key in (
        "commit", "branch", "environment", "built_at",
    )):
        raise SystemExit("Deployment metadata could not be verified")
    entries = history(ROOT, info)
    header = build_header(info, "DEMO DATA", "./history.html", "frontend")
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    before, found, rest = html.partition(START)
    _, end, after = rest.partition(END)
    if not found or not end:
        raise SystemExit("Build header markers missing")
    (output / "index.html").write_text(before + header + after, encoding="utf-8")
    (output / "onboarding.js").write_bytes((ROOT / "docs/onboarding.js").read_bytes())
    (output / "history.html").write_text(
        history_page(info, entries, home="./", header=header), encoding="utf-8",
    )
    (output / "build.json").write_text(json.dumps(info), encoding="utf-8")
    if args.target == "pilot":
        # This UI and backend share a source revision today. They retain separate identities.
        (output / "backend.json").write_text(json.dumps(info), encoding="utf-8")
        (output / "history.json").write_text(json.dumps(entries), encoding="utf-8")


if __name__ == "__main__":
    main()
