"""Prepare, validate or run one isolated read-only discoverability slot."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from uuid import uuid4
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "scripts" / "lighthouse-audit"
sys.path[:0] = [str(ROOT / "src"), str(CONFIG)]
from campaignrelay.private_evidence_files import parse_document, private_permissions, read_private, reject_links  # noqa: E402
from campaignrelay.private_discoverability import load_capture  # noqa: E402
from discoverability_runtime import BODY_LIMIT, BUDGET, HOSTS, PATHS, REDIRECTS, SLOT_SECONDS, redirect_path  # noqa: E402

STORE = ROOT / ".tokens" / "discoverability-pilot"
POLICIES = {"traditional", "ai_search", "training", "agent_access"}
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
RETENTION = timedelta(days=30)
IMAGE = "python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7"


def now():
    return datetime.now(timezone.utc)


def instant(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() != timedelta(0):
        raise ValueError("Expected UTC")
    return result


def run(*command, timeout=15, env=None, data=None):
    return subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          timeout=timeout, check=True, env=env).stdout


def revision():
    sha = run("git", "-C", str(ROOT), "rev-parse", "HEAD").decode("ascii").strip()
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Unknown revision")
    return sha


def clean_revision():
    if run("git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=all").strip():
        raise ValueError("Approve a clean checkout")
    return revision()


def private_directory(path):
    reject_links(path.parent)
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        if not path.is_dir():
            raise ValueError("Private directory required")
        private_permissions(path)
    else:
        private_permissions(path, create=True)


def write_private(path, document, *, exclusive=False):
    encoded = json.dumps(document, ensure_ascii=True, allow_nan=False).encode("ascii")
    if exclusive:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            private_permissions(path, create=True)
            stream.write(encoded)
        return
    descriptor, temporary = tempfile.mkstemp(prefix="report-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            private_permissions(Path(temporary), create=True)
            stream.write(encoded)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def approval_template(slot, sha):
    dev = slot == "dev"
    return {
        "schema_version": 1, "approved": False, "revision": sha, "slot": slot,
        "origin": f"https://{HOSTS[slot]}", "paths": list(PATHS), "expires": None, "retention_days": 30,
        "intent": {key: "block" if dev or key == "training" else "allow" for key in sorted(POLICIES)},
        "intentional_denial_paths": list(PATHS) if dev else [],
    }


def validate_approval(grant, slot, sha, current):
    template = approval_template(slot, sha)
    fixed = template.keys() - {"approved", "expires", "intent", "intentional_denial_paths"}
    if (grant.keys() != template.keys() or any(grant[key] != template[key] for key in fixed)
            or grant["approved"] is not True or type(grant["schema_version"]) is not int
            or type(grant["retention_days"]) is not int):
        raise ValueError("Approval does not match slot")
    expires = instant(grant["expires"])
    if not current < expires <= current + timedelta(minutes=15):
        raise ValueError("Approval expiry out of range")
    if (not isinstance(grant["intent"], dict) or grant["intent"].keys() != POLICIES
            or any(value not in ("allow", "block") for value in grant["intent"].values())):
        raise ValueError("Invalid policy intent")
    denied = grant["intentional_denial_paths"]
    if not isinstance(denied, list) or any(path not in PATHS for path in denied) or (slot == "prod" and denied):
        raise ValueError("Invalid intentional denial scope")
    return expires


class HeadLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.head = False
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self.head = True
        if self.head and tag == "link":
            attrs = dict(attrs)
            rel, href = attrs.get("rel"), attrs.get("href")
            if rel and href and "ard" in rel.lower().split() and len(self.links) < 5:
                self.links.append({"rel": "ard", "href": href[:2048]})

    def handle_endtag(self, tag):
        if tag == "head":
            self.head = False


def sitemap(body, origin):
    if re.search(r"<!DOCTYPE|<!ENTITY", body, re.I):
        return {"error": "DTD and entities are outside this check."}
    try:
        top = ElementTree.fromstring(body)
    except ElementTree.ParseError:
        return {"error": "Malformed XML or invalid sitemap root."}
    if top.tag not in {NS + "urlset", NS + "sitemapindex"}:
        return {"error": "Malformed XML or invalid sitemap root."}
    index = top.tag == NS + "sitemapindex"
    children = [child for child in top if child.tag.startswith(NS)]
    if not 1 <= len(children) <= 50000:
        return {"error": "Invalid sitemap entry count."}
    locations = []
    for child in children:
        loc = child.findall(NS + "loc")
        raw = (loc[0].text or "").strip() if len(loc) == 1 else ""
        try:
            parsed = urlsplit(raw)
        except ValueError:
            return {"error": "Invalid or out-of-scope sitemap entry."}
        if (child.tag != NS + ("sitemap" if index else "url") or not raw or len(raw) >= 2048 or len(loc[0])
                or f"{parsed.scheme}://{parsed.netloc.lower()}" != origin or "#" in raw
                or any(char.isspace() or char == "\\" or ord(char) < 32 for char in raw)):
            return {"error": "Invalid or out-of-scope sitemap entry."}
        locations.append(raw)
    return {"index": index, "locations": locations}


def validate_capture(raw, slot, started, finished):
    if raw["slot"] != slot:
        raise ValueError("Unexpected capture scope")
    responses, dispatches = raw["responses"], raw["dispatches"]
    if (not isinstance(dispatches, list) or len(dispatches) > BUDGET
            or set(dispatches) != responses.keys() or any(path not in PATHS for path in dispatches)):
        raise ValueError("Capture exceeds the approved budget or scope")
    for item in responses.values():
        if "status" not in item:
            if item.keys() != {"error"}:
                raise ValueError("Unexpected transport failure record")
            continue
        if (type(item["status"]) is not int or not 100 <= item["status"] <= 599
                or not started <= instant(item["receivedAt"]) <= finished
                or len(item["type"]) > 512 or len(item.get("location", "")) > 2048
                or len(item.get("body", "").encode("utf-8")) > BODY_LIMIT):
            raise ValueError("Unexpected response evidence")
    return raw


def assess_capture(raw, grant, *, offline):
    responses = raw["responses"]
    origin = grant["origin"]
    destination, visited = "/", set()
    home = responses.get(destination, {})
    while home.get("status") in REDIRECTS and destination not in visited:
        visited.add(destination)
        destination = redirect_path(HOSTS[grant["slot"]], destination, home.get("location"))
        home = responses.get(destination, {})
    parser = HeadLinks()
    if home.get("status") == 200 and home["type"].split(";")[0].strip().lower() in {
        "text/html", "application/xhtml+xml",
    }:
        parser.feed(home.get("body", ""))
        parser.close()
    receipts = [instant(item["receivedAt"]) for item in responses.values() if "receivedAt" in item]
    payload = {
        "scope": {"tenant": "brushbeats-local", "application": "brushbeats",
                  "environment": "development" if grant["slot"] == "dev" else "production"},
        "input": {"origin": origin, "paths": ["/"], "intent": grant["intent"], "responses": responses,
                  "candidatePaths": list(PATHS), "blockedPaths": grant["intentional_denial_paths"],
                  "homepage": {"url": origin + (destination or "/"), "headLinks": parser.links},
                  "audits": {"Lighthouse": None, "PageSpeed": None}, "applicable": {}},
        "xml": {origin + path: sitemap(item["body"], origin) for path, item in responses.items()
                if "body" in item and item["type"].split(";")[0].strip().lower() in {"application/xml", "text/xml"}},
        "retrievedAt": max(receipts).isoformat() if receipts else None, "fixture": offline,
    }
    return parse_document(run("node", str(ROOT / "scripts" / "assess_discoverability.cjs"),
                              data=json.dumps(payload).encode("utf-8"), timeout=15))


def cached_image():
    try:
        run("docker", "image", "inspect", IMAGE, "--format", "{{.Id}}")
    except subprocess.CalledProcessError:
        repository, digest = IMAGE.split("@")
        identifier = run("docker", "image", "inspect", digest, "--format", "{{.Id}}").decode().strip()
        entries = run("docker", "image", "ls", "--digests", "--no-trunc", "--format",
                      "{{.Repository}}:{{.Tag}} {{.Digest}} {{.ID}}").decode().splitlines()
        if identifier != digest or f"{repository} {digest} {digest}" not in entries:
            raise ValueError("Exact pinned image is not available locally") from None
        return identifier
    return IMAGE


def capture_container(slot, expires, *, offline, authorize):
    # Only use the local Docker engine and already installed, pinned image.
    if os.environ.get("DOCKER_HOST") or not run(
        "docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}",
    ).decode().strip().startswith(("npipe://", "unix://")):
        raise ValueError("Local Docker context required")
    image = cached_image()
    config = ["docker", "compose", "--env-file", os.devnull, "-p", "cr-discovery-" + uuid4().hex[:12],
              "-f", str(CONFIG / "discoverability.yaml")]
    if not offline:
        config.extend(["-f", str(CONFIG / "discoverability-live.yaml")])
    env = os.environ | {"DISCOVERY_IMAGE": image, "DISCOVERY_SLOT": slot, "DISCOVERY_MODE": "fixture" if offline else "live",
                        "DISCOVERY_EXPIRY": str(math.floor(expires.timestamp()))}
    started = now()
    try:
        run(*config, "up", "-d", "--wait", "--no-build", "--pull", "never", "gateway", env=env, timeout=25)
        authorize()
        budget = min(SLOT_SECONDS, (expires - now()).total_seconds())
        if budget <= 0:
            raise ValueError("Approval ended before worker startup")
        result = run(*config, "run", "--rm", "-T", "--no-deps", "--pull", "never", "worker",
                     env=env, timeout=budget)
        finished = now()
        return validate_capture(parse_document(result), slot, started, min(finished, expires))
    finally:
        run(*config, "down", "--remove-orphans", env=env, timeout=30)


def purge(store, current):
    count = 0
    folders = [store, *(store / slot for slot in HOSTS)]
    regression_root = store / "regression"
    if regression_root.exists():
        private_permissions(regression_root)
        for run_folder in regression_root.iterdir():
            regression_id(run_folder.name)
            private_permissions(run_folder)
            folders.extend(run_folder / slot for slot in HOSTS)
    for folder in folders:
        if not folder.exists():
            continue
        private_permissions(folder)
        for filename in ("report.json", "comparison.json"):
            path = folder / filename
            if path.exists() and instant(parse_document(read_private(path))["retain_until"]) <= current:
                path.unlink()
                count += 1
    return count


def regression_id(value):
    if not re.fullmatch(r"r-[a-z0-9][a-z0-9-]{0,44}", value):
        raise ValueError("Expected an independent regression run ID starting with r-")
    return value


def regression_baseline(slot, current, *, raw=None):
    folder = STORE / slot
    private_permissions(folder)
    marker = parse_document(read_private(folder / "attempted.json"))
    baseline = load_capture(read_private(folder / "report.json") if raw is None else raw, slot, current)
    first_receipt = next(item["received_at"] for item in baseline["receipts"] if item["received_at"])
    if (marker["slot"] != slot or "baseline_sha256" in baseline
            or instant(marker["claimed_at"]) > instant(first_receipt)):
        raise ValueError("Unexpected regression baseline provenance")
    return baseline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "fixture", "execute"):
        operation = commands.add_parser(command)
        operation.add_argument("slot", choices=HOSTS)
        operation.add_argument("--regression", type=regression_id)
        if command == "execute":
            operation.add_argument("--execute-approved", action="store_true", required=True)
    commands.add_parser("purge")
    args = parser.parse_args()
    try:
        STORE.parent.mkdir(exist_ok=True)
        private_directory(STORE)
        expired = purge(STORE, now())
        if args.command == "purge":
            print(f"Expired pilot reports removed: {expired}")
            return 0
        parent = STORE
        baseline = None
        if args.regression:
            baseline = regression_baseline(args.slot, now())
            for name in ("regression", args.regression):
                parent = parent / name
                private_directory(parent)
        folder = parent / args.slot
        private_directory(folder)
        approval = folder / "approval.json"
        fixture_passed = folder / "fixture-passed.json"
        sha = clean_revision() if args.command != "prepare" else revision()
        if args.command == "prepare":
            if approval.exists():
                read_private(approval)
            else:
                draft = approval_template(args.slot, sha)
                if baseline:
                    draft.update({"regression": args.regression, "baseline_sha256": baseline["fingerprint"],
                                  "intent": baseline["intent"], "intentional_denial_paths": baseline["intentional_denial_paths"]})
                write_private(approval, draft, exclusive=True)
            print("Independent approval file is ready for operator review.")
            return 0
        if args.command == "fixture":
            grant = approval_template(args.slot, sha)
            raw = capture_container(args.slot, now() + timedelta(minutes=2), offline=True, authorize=lambda: None)
            assessment = assess_capture(raw, grant, offline=True)
            states = {item["id"]: item["status"] for item in assessment["checks"]}
            expected = {"robots": "passed", "llms": "optional", "ard": "optional" if args.slot == "dev" else "failed",
                        "sitemap-0": "intentionally_blocked" if args.slot == "dev" else "failed"}
            if (raw["dispatches"] != list(PATHS) or raw["stop"] is not None
                    or any(states.get(key) != value for key, value in expected.items())
                    or args.slot == "dev" and assessment["recommendations"]):
                raise ValueError("Fixture acceptance failed")
            write_private(fixture_passed, {"revision": sha, "slot": args.slot})
            print("Isolated fixture slot passed.")
            return 0
        if parse_document(read_private(fixture_passed)) != {"revision": sha, "slot": args.slot}:
            raise ValueError("Isolated fixture acceptance required for this revision")
        snapshot = read_private(approval)
        grant = parse_document(snapshot)
        if baseline:
            if grant.pop("regression") != args.regression or grant.pop("baseline_sha256") != baseline["fingerprint"]:
                raise ValueError("Regression approval does not match the original capture")
        expires = validate_approval(grant, args.slot, sha, now())
        marker = folder / "attempted.json"
        if marker.exists() or (folder / "report.json").exists():
            raise ValueError("Independent slot already claimed")

        def authorize():
            if read_private(approval) != snapshot or clean_revision() != sha or now() >= expires:
                raise ValueError("Approval changed before dispatch")
            if baseline and regression_baseline(args.slot, now())["fingerprint"] != baseline["fingerprint"]:
                raise ValueError("Regression baseline changed before dispatch")
            write_private(marker, {"slot": args.slot, "claimed_at": now().isoformat()}, exclusive=True)

        raw = capture_container(args.slot, expires, offline=False, authorize=authorize)
        if read_private(approval) != snapshot:
            raise ValueError("Approval changed during capture")
        assessment = assess_capture(raw, grant, offline=False)
        created = now()
        report = {
            "schema_version": 1, "revision": sha, "origin": grant["origin"], "created_at": created.isoformat(),
            "retain_until": (created + RETENTION).isoformat(), "intent": grant["intent"],
            "intentional_denial_paths": grant["intentional_denial_paths"], "capture": raw, "growth_advisor": assessment,
        }
        if baseline:
            report["baseline_sha256"] = baseline["fingerprint"]
        write_private(folder / "report.json", report, exclusive=True)
        print("Protected slot report saved." if raw["stop"] is None else "Protected partial slot report saved.")
        return 0 if raw["stop"] is None else 2
    except (KeyError, AttributeError, OSError, TypeError, ValueError, subprocess.SubprocessError):
        print("Pilot stopped. Check the local runtime, fixture acceptance, slot approval and protected storage.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
