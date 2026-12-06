"""Build the static artifact and, for a container, independent backend metadata."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from campaignrelay.build_info import DEMO_SCRIPTS, build_header, history, history_page, source_build  # noqa: E402
from campaignrelay.growth_ui import DEMO_PROFILE, demo_snapshots, render_growth  # noqa: E402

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
    landing = (before + header + after).replace(
        '<nav aria-label="Workspace sections">', '<nav aria-label="Workspace sections">'
        '<a href="./growth.html" style="align-self:center;padding:0 .8rem;white-space:nowrap">Growth Intelligence</a>',
        1,
    )
    (output / "index.html").write_text(landing, encoding="utf-8")
    for script in DEMO_SCRIPTS:
        (output / script).write_bytes((ROOT / "docs" / script).read_bytes())
    (output / "history.html").write_text(
        history_page(info, entries, home="./", header=header), encoding="utf-8",
    )
    (output / "build.json").write_text(json.dumps(info), encoding="utf-8")
    now = datetime.now(timezone.utc)
    current, previous = demo_snapshots(now)
    (output / "growth.html").write_text(render_growth(
        DEMO_PROFILE, current, previous, now=now, header=header,
        navigation='<nav style="padding:.8rem 1rem"><a href="./">Synthetic workspace</a></nav>',
    ), encoding="utf-8")
    if args.target == "pilot":
        # This UI and backend share a source revision today. They retain separate identities.
        (output / "backend.json").write_text(json.dumps(info), encoding="utf-8")
        (output / "history.json").write_text(json.dumps(entries), encoding="utf-8")


if __name__ == "__main__":
    main()
