"""Validate bounded pilot artifacts and compare owner-local discoverability evidence."""

from __future__ import annotations

from datetime import datetime, timedelta
from hashlib import sha256
import re
from typing import Any
from urllib.parse import urljoin

from campaignrelay.private_evidence_files import parse_document

ADAPTER = "ai-discoverability-pilot-v1"
SOURCE = "ai_discoverability"
SITES = {"dev": ("development", "https://dev.brushbeats.ca"),
         "prod": ("production", "https://brushbeats.ca")}
PATHS = ("/", "/robots.txt", "/sitemap.xml", "/llms.txt", "/.well-known/ard.json")
POLICIES = {"traditional", "ai_search", "training", "agent_access"}
STATUSES = {"passed", "failed", "intentionally_blocked", "optional",
            "unavailable", "unsupported", "not_applicable"}
REDIRECTS = {301, 302, 303, 307, 308}
SHA = re.compile(r"[a-f0-9]{40}")
DIGEST = re.compile(r"[a-f0-9]{64}")


def utc(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.utcoffset() != timedelta(0):
        raise ValueError("Expected a recorded UTC timestamp")
    return result


def _receipts(capture: dict[str, Any], created: datetime, origin: str) -> list[dict[str, Any]]:
    paths, responses = capture["dispatches"], capture["responses"]
    if (not isinstance(paths, list) or not 1 <= len(paths) <= 5 or len(set(paths)) != len(paths)
            or any(path not in PATHS for path in paths) or set(paths) != responses.keys()
            or (capture["stop"] is None and set(paths) != set(PATHS))):
        raise ValueError("Unexpected capture routes or budget")
    records: list[dict[str, Any]] = []
    received: list[datetime] = []
    for path in paths:
        row = responses[path]
        if "status" not in row:
            if set(row) != {"error"}:
                raise ValueError("Unexpected transport failure record")
            records.append({"path": path, "status": None, "received_at": None})
            continue
        status, content_type, original_time = row["status"], row["type"], row["receivedAt"]
        receipt = utc(original_time)
        if (type(status) is not int or not 100 <= status <= 599
                or not isinstance(content_type, str) or len(content_type) > 512
                or not content_type.isascii() or any(ord(char) < 32 or ord(char) == 127 for char in content_type)
                or receipt > created or (received and receipt < received[-1])
                or len(row.get("body", "").encode("utf-8")) > 512 * 1024):
            raise ValueError("Unexpected HTTP receipt")
        received.append(receipt)
        record = {"path": path, "status": status, "content_type": content_type, "received_at": original_time}
        if status in REDIRECTS:
            location = row.get("location", "")
            if not isinstance(location, str) or len(location) > 2048:
                raise ValueError("Unexpected redirect receipt")
            target = urljoin(origin + path, location) if location and not re.search(r"[\s\\?#]", location) else ""
            record["redirect_path"] = next((candidate for candidate in PATHS if target == origin + candidate), None)
        records.append(record)
    if not received or received[-1] - received[0] > timedelta(seconds=60):
        raise ValueError("Missing or inconsistent receipt timestamps")
    return records


def normalize_discoverability(report: dict[str, Any], slot: str, now: datetime) -> dict[str, Any]:
    environment, origin = SITES[slot]
    scope = {"tenant": "brushbeats-local", "application": "brushbeats", "environment": environment}
    capture, advisor = report["capture"], report["growth_advisor"]
    evidence, = advisor["evidence"]
    created, deadline = utc(report["created_at"]), utc(report["retain_until"])
    if (type(report["schema_version"]) is not int or report["schema_version"] != 1
            or not SHA.fullmatch(report["revision"]) or report["origin"] != origin or capture["slot"] != slot
            or advisor["scope"] != scope or evidence["scope"] != scope
            or evidence["source"] != SOURCE or evidence["origin"] != "measured"
            or evidence["period"] != "Bounded read-only capture"
            or not created <= now < deadline or deadline != created + timedelta(days=30)):
        raise ValueError("Unexpected discoverability scope, provenance or retention")
    intent, denied = report["intent"], report["intentional_denial_paths"]
    if (not isinstance(intent, dict) or intent.keys() != POLICIES
            or any(value not in ("allow", "block") for value in intent.values())
            or not isinstance(denied, list) or any(path not in PATHS for path in denied)
            or len(denied) != len(set(denied)) or (slot == "prod" and denied)):
        raise ValueError("Unexpected declared intent")
    receipts = _receipts(capture, created, origin)
    observed = [row["received_at"] for row in receipts if row["received_at"] is not None]
    if evidence["retrievedAt"] != observed[-1] or advisor["checks"] != evidence["checks"]:
        raise ValueError("Discovery evidence differs from its recorded receipts")
    checks = {}
    for row in advisor["checks"]:
        identifier, state = row["id"], row["status"]
        if (not re.fullmatch(r"[a-zA-Z0-9_-]{1,96}", identifier) or identifier in checks or state not in STATUSES):
            raise ValueError("Unexpected discovery finding")
        checks[identifier] = {"status": state}
        if identifier in POLICIES:
            match = re.match(r"^Declared (allow|block) · observed (allow|block|mixed|unknown)\.", row["detail"])
            if match:
                if match[1] != intent[identifier]:
                    raise ValueError("Discovery finding differs from declared intent")
                checks[identifier]["observed"] = match[2]
            elif state != "unavailable":
                raise ValueError("Missing policy observation")
            if identifier == "agent_access" and state == "unavailable" and " / disallow " in row["evidence"]:
                checks[identifier]["robots_preference"] = "block"
        if identifier.startswith("sitemap-") and state == "failed" and slot == "dev" and intent["traditional"] == "block":
            if re.fullmatch(r"\d+ in-scope URL\(s\)\. Includes URLs blocked for Googlebot\.", row["detail"]):
                checks[identifier]["status"] = "intentionally_blocked"
        if identifier.startswith("ard") and state == "failed" and row["detail"].startswith("HTML served"):
            checks[identifier]["reason"] = "html_fallback"
        if identifier == "llms" and row.get("qualityGap") is True and state == "passed":
            checks[identifier]["reason"] = "thin_guidance"
    if not (POLICIES | {"robots", "homepage", "llms", "ard"}) <= checks.keys():
        raise ValueError("Missing core discovery findings")
    coverage = evidence["coverage"]
    if coverage not in {"complete", "partial", "unavailable"}:
        raise ValueError("Unknown discovery coverage")
    result = {
        "source": SOURCE, "scope": scope, "origin": "verified", "adapter": ADAPTER, "coverage": coverage,
        "binding": {"origin": origin, "slot": slot, "revision": report["revision"]},
        "version": 1, "metrics": {}, "period": [utc(observed[0]).date().isoformat(), utc(observed[-1]).date().isoformat()],
        "reporting_timezone": "UTC", "retrieved_at": observed[-1], "time_provenance": "gateway UTC HTTP receipt",
        "captured_report_created_at": report["created_at"], "source_retain_until": report["retain_until"],
        "intent": intent, "intentional_denial_paths": denied, "receipts": receipts, "checks": checks,
    }
    if "baseline_sha256" in report:
        if not DIGEST.fullmatch(report["baseline_sha256"]):
            raise ValueError("Unexpected regression baseline digest")
        result["baseline_sha256"] = report["baseline_sha256"]
    return result


def discoverability_actions(record: dict[str, Any]) -> list[dict[str, str]]:
    actions = []
    for identifier, finding in record["checks"].items():
        if identifier in POLICIES and finding["status"] == "failed":
            title, priority = f"Reconcile {identifier.replace('_', ' ')} policy", "high"
            prompt = f"Review the delivered robots and edge policy. The approved intent is {record['intent'][identifier]}. Verify the same scoped route after a separately approved change."
        elif identifier == "agent_access" and finding["status"] == "unavailable":
            title, priority = "Verify user-initiated agent access", "medium"
            prompt = ("Check origin and CDN enforcement independently of the robots declaration. Preserve the approved "
                      "search and training preferences, and verify user-initiated access with separately approved evidence.")
        elif finding.get("reason") == "html_fallback":
            title, priority = "Fix the ARD route fallback", "medium"
            prompt = ("Route the manifest ahead of the SPA catch-all. Serve valid JSON if a manifest is published, "
                      "or return an explicit 404 or 410.")
        elif finding["status"] == "failed" and identifier.startswith(("sitemap-", "ard", "llms", "robots", "homepage")):
            title, priority = f"Review {identifier.split('-')[0]} delivery", "medium"
            prompt = "Inspect this captured route's status, media type and format. Check the same route after an approved correction."
        elif finding.get("reason") == "thin_guidance":
            title, priority = "Improve llms.txt guidance", "low"
            prompt = "Add a concise summary and descriptions for useful public resource links."
        else:
            continue
        actions.append({"priority": priority, "source": SOURCE, "title": title, "developer_prompt": prompt,
                        "confidence": "bounded observation", "evidence_fingerprint": record["fingerprint"],
                        "evidence_finding_id": identifier})
    return actions


def load_capture(raw: bytes, slot: str, now: datetime) -> dict[str, Any]:
    return normalize_discoverability(parse_document(raw), slot, now) | {"fingerprint": sha256(raw).hexdigest()}


def compare_captures(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    same = before["scope"] == after["scope"] and before["binding"]["origin"] == after["binding"]["origin"]
    if same and (after.get("baseline_sha256") != before["fingerprint"]
                 or utc(after["retrieved_at"]) <= utc(before["retrieved_at"])):
        raise ValueError("Follow-up does not bind to the original capture")
    changes = []
    unknown = {"unavailable", "unsupported", "not_applicable"}
    for key in sorted(before["checks"].keys() | after["checks"].keys()):
        old, new = before["checks"].get(key, {}), after["checks"].get(key, {})
        old_state, new_state = old.get("status", "unavailable"), new.get("status", "unavailable")
        if not same:
            change = "shared_failure" if old_state == new_state == "failed" else "scope_comparison"
        elif key in POLICIES and before["intent"][key] != after["intent"][key]:
            change = "intent_changed"
        elif old_state in unknown or new_state in unknown:
            change = "inconclusive"
        elif old_state != "failed" and new_state == "failed":
            change = "regression"
        elif old_state == "failed" and new_state != "failed":
            change = "resolved"
        else:
            change = "unchanged" if old == new else "changed"
        changes.append({"finding_id": key, "before": old_state, "after": new_state, "change": change,
                        "before_intent": before["intent"].get(key), "after_intent": after["intent"].get(key)})
    captures = [{key: item[key] for key in ("scope", "binding", "fingerprint", "retrieved_at")} for item in (before, after)]
    return {"schema_version": 1, "mode": "regression" if same else "environment_comparison",
            "captures": captures, "findings": changes,
            "retain_until": min((before["source_retain_until"], after["source_retain_until"]), key=utc),
            "recommendations": discoverability_actions(before) + discoverability_actions(after)}
