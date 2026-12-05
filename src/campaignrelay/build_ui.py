"""HTML build headers and the independent frontend/backend identity endpoint."""
from __future__ import annotations

from functools import lru_cache
from html import escape
import json
import re
from base64 import b64encode
from hashlib import sha256
import os
from pathlib import Path
from typing import Any

from campaignrelay.build_info import ROOT, build_header, history, history_page, read_build, runtime_build


def pilot_runtime() -> bool:
    return os.getenv("CAMPAIGNRELAY_RUNTIME", "local") == "pilot"


def artifact_directory() -> Path:
    return Path(os.getenv("CAMPAIGNRELAY_WEB_ARTIFACT", str(ROOT / "dist")))


def frontend_build() -> dict[str, Any]:
    return read_build(artifact_directory() / "build.json")


def page_header(source: str, *, frontend: bool = False) -> str:
    backend = build_header(runtime_build(), source, "/history", "backend")
    if pilot_runtime() and frontend:
        return build_header(frontend_build(), source, "/demo/history.html", "frontend") + backend
    return backend


@lru_cache(maxsize=1)
def _local_history() -> dict[str, Any]:
    return history(ROOT, runtime_build())


def version_history(source: str) -> str:
    try:
        if pilot_runtime():
            entries = json.loads((artifact_directory() / "history.json").read_text(encoding="utf-8"))
        else:
            entries = _local_history()
    except (OSError, ValueError):
        entries = {"production": [], "development": [], "versions": []}
    header = page_header(source)
    if pilot_runtime():
        header += pilot_navigation("/history")
    return history_page(runtime_build(), entries, home="/analytics", header=header)


def content_policy(html: str = "") -> str:
    hashes = "".join(
        " 'sha256-" + b64encode(sha256(script.encode()).digest()).decode() + "'"
        for script in re.findall(r"<script>(.*?)</script>", html, re.DOTALL)
    )
    return (
        f"default-src 'none'; script-src 'self'{hashes}; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'; form-action 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    )


def pilot_navigation(active: str) -> str:
    links = (
        ("/analytics", "Pilot analytics"),
        ("/growth", "Growth Intelligence"),
        ("/demo/", "Synthetic workspace"),
        ("/history", "Build history"),
    )
    items = []
    for path, label in links:
        current = ' aria-current="page"' if path == active else ""
        items.append(f'<a href="{path}"{current}>{label}</a>')
    return (
        '<nav aria-label="Authenticated pilot" style="display:flex;flex-wrap:wrap;gap:1rem;'
        'padding:.6rem .8rem;font:15px system-ui">' + "".join(items) + "</nav>"
    )


def hosted_frontend(html: str) -> str:
    intro = (
        page_header("DEMO DATA") + pilot_navigation("/demo/")
        + '<p style="margin:.5rem .8rem;font:15px system-ui"><strong>Synthetic workspace.</strong> '
        'Saved settings and simulated connections stay in this browser. '
        'The pilot uses its server-side BrushBeats development binding for analytics.</p>'
    )
    return html.replace("<body>", "<body>" + intro, 1)


def status_label(state: str) -> str:
    return "LIVE GA4" if state in {"ready", "empty_stream"} else "DISCONNECTED"


def unavailable_page(message: str) -> str:
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>CampaignRelay</title><body>'
        + page_header("DISCONNECTED", frontend=True)
        + f"<main><h1>CampaignRelay</h1><p>{escape(message)}</p></main></body></html>"
    )
