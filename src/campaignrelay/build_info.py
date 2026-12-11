"""Build identity and release history derived from the checked-out source."""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from html import escape
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

REPOSITORY = "https://github.com/fitzgr/CampaignRelay"
SHA = re.compile(r"[0-9a-f]{40}")
ROOT = Path(__file__).resolve().parents[2]
FIELDS = ("version", "environment", "branch", "commit", "built_at")
DEMO_SCRIPTS = (
    "onboarding.js", "campaign.js", "ads.js", "advertising-ui.js", "marketing.js", "marketing-ui.js",
    "organic.js", "discoverability.js", "market.js", "market-ui.js", "growth-advisor.js",
)


def git(root: Path, *args: str, fallback: str = "") -> str:
    try:
        return subprocess.check_output(
            ("git", "-C", str(root), *args), stderr=subprocess.DEVNULL, encoding="utf-8",
        ).strip()
    except (OSError, subprocess.CalledProcessError, UnicodeError):
        return fallback


def source_build(root: Path, target: str) -> dict[str, Any]:
    """Pin hosted builds to the provider's immutable revision and actual checkout."""
    head = git(root, "rev-parse", "--verify", "HEAD")
    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    info: dict[str, Any] = {
        "version": "v" + version.replace(".dev0", "-dev"),
        "environment": "LOCAL" if target == "local" else "UNKNOWN",
        "branch": "UNKNOWN", "commit": "UNKNOWN", "built_at": "UNKNOWN", "dirty": None,
    }
    if not SHA.fullmatch(head):
        return info

    status = git(root, "status", "--porcelain=v1", fallback="UNKNOWN")
    if target == "local":
        branch = git(root, "symbolic-ref", "--short", "-q", "HEAD")
        info["dirty"] = bool(status) if status != "UNKNOWN" else None
    else:
        branch_key, sha_key, channel, branch_required = {
            "cloudflare": ("CF_PAGES_BRANCH", "CF_PAGES_COMMIT_SHA", "DEV", "develop"),
            "github": ("GITHUB_REF_NAME", "GITHUB_SHA", "PROD", "main"),
            "pilot": ("CAMPAIGNRELAY_BUILD_BRANCH", "CAMPAIGNRELAY_BUILD_SHA", "DEV", "develop"),
        }[target]
        branch = os.getenv(branch_key, "")
        if branch != branch_required or os.getenv(sha_key) != head or status:
            return info
        info.update(environment=channel, dirty=False)

    timestamp = "UNKNOWN"
    try:
        timestamp = datetime.now(ZoneInfo("America/Toronto")).strftime("%Y-%m-%d %H:%M:%S %Z")
        timestamp += " (America/Toronto)"
    except ZoneInfoNotFoundError:
        pass
    info.update(branch=branch or "UNKNOWN", commit=head, built_at=timestamp)
    return info


def history(root: Path, info: dict[str, Any]) -> dict[str, Any]:
    commit = info["commit"]
    development = []
    if SHA.fullmatch(commit) and info["environment"] != "PROD":
        for line in git(root, "log", "-60", "--format=%H%x09%cI%x09%s", commit).splitlines():
            sha, _, remainder = line.partition("\t")
            date, _, message = remainder.partition("\t")
            if SHA.fullmatch(sha):
                development.append({"commit": sha, "date": date[:10], "description": message})
    releases = json.loads((root / "releases.json").read_text(encoding="utf-8"))
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    versions = re.findall(r"^## (v[0-9.]+) — (.*)$", changelog, re.MULTILINE)
    return {"development": development, "production": releases, "versions": versions}


def read_build(path: Path) -> dict[str, Any]:
    unknown = {**dict.fromkeys(FIELDS, "UNKNOWN"), "dirty": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return unknown
        patterns = {
            "version": r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.]+)?",
            "environment": r"(?:DEV|PROD|LOCAL)",
            "branch": r"[A-Za-z0-9._/-]{1,120}",
            "commit": SHA.pattern,
            "built_at": r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} (?:EST|EDT) \(America/Toronto\)",
        }
        return {
            **{key: value if isinstance(value := data.get(key), str)
               and re.fullmatch(pattern, value) else "UNKNOWN"
               for key, pattern in patterns.items()},
            "dirty": data.get("dirty") if type(data.get("dirty")) is bool else None,
        }
    except (OSError, ValueError):
        return unknown


@lru_cache(maxsize=1)
def _local_build() -> dict[str, Any]:
    return source_build(ROOT, "local")


def runtime_build() -> dict[str, Any]:
    path = os.getenv("CAMPAIGNRELAY_BACKEND_BUILD", "")
    if path:
        return read_build(Path(path))
    elif (ROOT / ".git").exists() and (ROOT / "pyproject.toml").is_file():
        return _local_build()
    return {**dict.fromkeys(FIELDS, "UNKNOWN"), "dirty": None}


def commit_link(sha: str) -> str:
    if not SHA.fullmatch(sha):
        return "UNKNOWN"
    return f'<a href="{REPOSITORY}/commit/{sha}"><code>{sha[:7]}</code></a>'


def build_header(info: dict[str, Any], source: str, history_url: str,
                 component: str = "") -> str:
    commit = info["commit"]
    full_sha = (
        f'<details><summary>Full SHA</summary><input aria-label="Full commit SHA" '
        f'size="42" style="max-width:90vw;font-family:monospace" readonly value="{commit}"></details>'
        if SHA.fullmatch(commit) else ""
    )
    dirty = " · Uncommitted changes" if info.get("dirty") is True else ""
    title = "CampaignRelay" + (f" {component}" if component else "")
    return (
        '<aside class="cr-build" aria-label="Build identification" '
        'style="display:flex;align-items:baseline;flex-wrap:wrap;gap:.4rem .8rem;'
        'padding:.5rem .8rem;border-bottom:1px solid #90a2b4;font:14px system-ui;'
        'overflow-wrap:anywhere">'
        f'<strong>{escape(title)}</strong><span>{escape(info["environment"])} · '
        f'{escape(info["version"])} · {escape(info["branch"])}{dirty}</span>'
        f'<span>Commit {commit_link(commit)}</span>{full_sha}'
        f'<span>Built {escape(info["built_at"])}</span><strong>{escape(source)}</strong>'
        f'<a href="{escape(history_url, quote=True)}">Version history</a></aside>'
    )


def history_page(info: dict[str, Any], entries: dict[str, Any], *, home: str,
                 header: str) -> str:
    releases = "".join(
        f'<li><strong>{escape(item["version"])}</strong> · {escape(item["date"])} · '
        f'{commit_link(item["commit"])}<p>{escape(item["description"])}</p></li>'
        for item in entries["production"]
    )
    commits = "".join(
        f'<li>{escape(item["date"])} · {commit_link(item["commit"])} · '
        f'{escape(item["description"])}</li>' for item in entries["development"]
    )
    versions = "".join(
        f'<li><strong>{escape(version)}</strong> · {escape(description)}</li>'
        for version, description in entries.get("versions", [])
    )
    development = (
        f'<h2>Development history</h2><p>Build version {escape(info["version"])}</p>'
        f'<ul>{versions}</ul><h3>Recent commits</h3><ol>{commits}</ol>' if commits else
        '<h2>Development history</h2><p>Development commits are listed in development builds.</p>'
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>CampaignRelay version history</title></head><body>'
        f'{header}<main style="max-width:65rem;margin:2rem auto;padding:0 1rem;font:16px system-ui">'
        f'<a href="{escape(home, quote=True)}">Back to CampaignRelay</a><h1>Version history</h1>'
        f'<h2>Production releases</h2><ol>{releases}</ol>{development}</main></body></html>'
    )
