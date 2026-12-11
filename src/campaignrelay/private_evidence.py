"""Offline import, assessment, and retention for approved local evidence."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from typing import Any

from campaignrelay.private_discoverability import SOURCE, compare_captures, discoverability_actions
from campaignrelay.private_evidence_adapters import normalize, timestamp
from campaignrelay.private_evidence_files import parse_document, private_permissions, read_private
from campaignrelay.site_health import _AUDITS
from campaignrelay.web_health import FIELD_ACTIONS

SOURCES = ("ga4", "ads", "search_console", "lighthouse", "pagespeed", "crux", SOURCE)


def development_scope(tenant: str, application: str) -> dict[str, str]:
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", part)
           for part in (tenant, application)):
        raise ValueError("Invalid application scope")
    return {"tenant": tenant, "application": application, "environment": "development"}


def _filename(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}\.json", name):
        raise ValueError("Expected a local JSON filename")
    return name


@contextmanager
def _store(root: Path) -> Iterator[sqlite3.Connection]:
    private_permissions(root)
    path = root / "evidence.sqlite3"
    try:
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    except FileExistsError:
        private_permissions(path)
    else:
        private_permissions(path, create=True)
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unexpected private store")
    for suffix in ("-journal", "-wal", "-shm"):
        sidecar = path.with_name(path.name + suffix)
        if os.path.lexists(sidecar):
            private_permissions(sidecar)
            if not sidecar.is_file() or sidecar.stat().st_nlink != 1:
                raise ValueError("Unexpected store sidecar")
    database = sqlite3.connect(path)
    try:
        database.execute("PRAGMA secure_delete = ON")
        database.execute("PRAGMA temp_store = MEMORY")
        database.execute("BEGIN IMMEDIATE")
        database.execute("""CREATE TABLE IF NOT EXISTS evidence (
            fingerprint TEXT PRIMARY KEY,
            imported_at TEXT NOT NULL,
            retain_until TEXT NOT NULL,
            tenant TEXT,
            application TEXT,
            payload TEXT
        )""")
        yield database
        database.commit()
    finally:
        database.close()


def _invalidate(root: Path) -> None:
    # Unlinking a fixed name never follows a link or modifies its target.
    (root / "assessment.json").unlink(missing_ok=True)


def _purge(database: sqlite3.Connection, root: Path, now: datetime) -> int:
    expired = database.execute(
        "SELECT fingerprint, retain_until FROM evidence WHERE payload IS NOT NULL",
    ).fetchall()
    hashes = [(fingerprint,) for fingerprint, deadline in expired if timestamp(deadline) <= now]
    if hashes:
        _invalidate(root)
        database.executemany(
            "UPDATE evidence SET payload=NULL, tenant=NULL, application=NULL WHERE fingerprint=?", hashes,
        )
    return len(hashes)


def import_artifact(root: Path, approval_name: str, tenant: str, application: str, now: datetime,
                    *, clock: Callable[[], datetime] | None = None) -> str:
    scope = development_scope(tenant, application)
    private_permissions(root)
    private_permissions(root / "approvals")
    private_permissions(root / "inbox")
    approval_path = root / "approvals" / _filename(approval_name)
    original = read_private(approval_path)
    approval = parse_document(original)
    expiry = timestamp(approval["expires"])
    retention = timestamp(approval["retain_until"])
    if (type(approval.get("schema_version")) is not int or approval["schema_version"] != 1
            or approval["approved"] is not True or approval["scope"] != scope
            or expiry <= now or retention <= now
            or not re.fullmatch(r"[a-f0-9]{64}", approval["sha256"])):
        raise ValueError("Missing, expired or mismatched import approval")
    artifact = read_private(root / "inbox" / _filename(approval["artifact"]))
    fingerprint = sha256(artifact).hexdigest()
    if fingerprint != approval["sha256"]:
        raise ValueError("Artifact fingerprint mismatch")
    payload = normalize(parse_document(artifact), approval, now)
    payload.update({"fingerprint": fingerprint, "imported_at": now.isoformat(),
                    "retain_until": retention.isoformat()})
    with _store(root) as database:
        _purge(database, root, now)
        if read_private(approval_path) != original or min(expiry, retention) <= (clock() if clock else now):
            raise ValueError("Import approval changed")
        if database.execute("SELECT 1 FROM evidence WHERE fingerprint=?", (fingerprint,)).fetchone():
            raise ValueError("Duplicate artifact")
        _invalidate(root)
        database.execute(
            "INSERT INTO evidence VALUES (?, ?, ?, ?, ?, ?)",
            (fingerprint, now.isoformat(), retention.isoformat(), tenant, application,
             json.dumps(payload, allow_nan=False)),
        )
    return fingerprint


def _assessment(scope: dict[str, str], records: list[dict[str, Any]], now: datetime) -> dict[str, Any]:
    actions: list[dict[str, str]] = []

    def add(priority: str, source: str, title: str, prompt: str, confidence: str,
            reference: str | None = None) -> None:
        action = dict(priority=priority, source=source, title=title, developer_prompt=prompt,
                      confidence=confidence)
        if reference:
            action["evidence_fingerprint"] = reference
        actions.append(action)

    for record in records:
        source, metrics = record["source"], record["metrics"]
        record["age_days"] = (now - timestamp(record["retrieved_at"])).days
        record["confidence"] = {
            "complete": "verified for its recorded scope and period",
            "partial": "limited by partial coverage",
            "unavailable": "coverage only",
        }[record["coverage"]]
        if source == SOURCE:
            actions.extend(discoverability_actions(record))
            continue
        if record["coverage"] != "complete":
            continue
        if source == "crux":
            for key, (good, poor, title, prompt) in FIELD_ACTIONS.items():
                value = metrics.get(f"field_p75_{key}")
                if value is not None and value > good:
                    add("high" if value > poor else "medium", source, title,
                        prompt + " Compare the same URL, device and a later CrUX collection window.",
                        "moderate", record["fingerprint"])
        if source in {"pagespeed", "lighthouse"}:
            for audit in record.get("findings", []):
                title, prompt = _AUDITS[audit]
                add("medium", source, title, prompt + " Verify with an equivalent lab profile.",
                    "moderate", record["fingerprint"])
    ga4 = any(row["coverage"] == "complete" and row["metrics"].get("configured_goal_events", 0) > 0
              for row in records if row["source"] == "ga4")
    ads = any(row["coverage"] == "complete" for row in records if row["source"] == "ads")
    lab = any(row["coverage"] == "complete" for row in records if row["source"] in {"lighthouse", "pagespeed"})
    if not ga4:
        add("high", "ga4", "Verify the primary conversion", "Reproduce the selected goal in the approved "
            "development application and check event routing and collection.", "limited")
    add("high", "ads", "Verify Google Ads conversion mapping", "Confirm the approved campaign's Ads "
        "conversion definition and its intended application mapping using separate evidence.", "limited")
    if not ads:
        add("medium", "ads", "Review campaign coverage", "Confirm the account and campaign binding and "
            "review the missing reporting period before evaluating campaign outcomes.", "limited")
    if not lab:
        add("medium", "lighthouse", "Review landing page evidence", "Review the authorized landing page and "
            "record a comparable device-level lab observation when separately approved.", "limited")
    priority = {"high": 0, "medium": 1, "low": 2}
    actions.sort(key=lambda item: priority[item["priority"]])
    covered = {row["source"] for row in records if row["coverage"] != "unavailable"}
    gaps = {
        "ga4": "The development primary conversion still needs an observed and verified event.",
        "search_console": "Organic query and landing-page visibility remain unmeasured.",
        "crux": "Page-level field performance remains unmeasured.",
    }
    discovery = {row["fingerprint"]: row for row in records if row["source"] == SOURCE}
    regressions = []
    for row in discovery.values():
        baseline = discovery.get(row.get("baseline_sha256"))
        if baseline and timestamp(row["retrieved_at"]) > timestamp(baseline["retrieved_at"]):
            comparison = compare_captures(baseline, row)
            regressions.append({key: comparison[key] for key in ("captures", "findings", "retain_until")})
    return {
        "schema_version": 1, "scope": scope, "generated_at": now.isoformat(),
        "retain_until": min((timestamp(row["retain_until"]) for row in records), default=None),
        "executive_summary": f"{len(covered)} of {len(SOURCES)} sources supplied usable evidence. "
                             "Resolve conversion measurement before using campaign results to guide spending. "
                             + ("Use the device-specific lab findings to prioritize landing-page work." if lab
                                else "Landing-page lab evidence is incomplete."),
        "advertising_readiness": {"status": "requires_review", "ga4_goal_observed": ga4,
                                  "complete_ads_report": ads, "complete_lab_audit": lab,
                                  "conversion_mapping": "unverified"},
        "evidence": records,
        "sources_without_usable_coverage": sorted(set(SOURCES) - covered),
        "recommendations": actions,
        "discoverability_regressions": regressions,
        "zero_spend_marketing": [
            "Review the homepage headline and primary call to action against the first step in the conversion flow.",
            "Draft a consistent UTM naming convention for owned links and test it on development.",
            "Use verified lab audit findings to prioritize technical SEO and mobile usability fixes.",
        ],
        "measurement_gaps": [
            "The Google Ads conversion definition and its application mapping are unverified.",
            *(message for source, message in gaps.items()
              if (source == "ga4" and not ga4) or (source != "ga4" and source not in covered)),
        ],
        "limitations": ["Each observation retains its own device, reporting period and provenance.",
                        "No cross-provider attribution or outcome totals were derived."],
    }


def assess(root: Path, tenant: str, application: str, now: datetime) -> None:
    scope = development_scope(tenant, application)
    with _store(root) as database:
        _purge(database, root, now)
        rows = database.execute(
            "SELECT payload FROM evidence WHERE tenant=? AND application=? AND payload IS NOT NULL "
            "ORDER BY imported_at, fingerprint", (tenant, application),
        )
        result = _assessment(scope, [json.loads(row[0]) for row in rows], now)
        retention = result["retain_until"]
        result["retain_until"] = retention.isoformat() if retention else None
        descriptor, temporary = tempfile.mkstemp(prefix="advisor-", dir=root)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as output:
                private_permissions(Path(temporary), create=True)
                json.dump(result, output, indent=2, allow_nan=False)
            os.replace(temporary, root / "assessment.json")
        finally:
            Path(temporary).unlink(missing_ok=True)


def purge(root: Path, now: datetime) -> int:
    with _store(root) as database:
        return _purge(database, root, now)


def delete(root: Path, tenant: str, application: str, fingerprint: str, now: datetime) -> None:
    development_scope(tenant, application)
    if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise ValueError("Invalid fingerprint")
    with _store(root) as database:
        _purge(database, root, now)
        result = database.execute(
            "UPDATE evidence SET payload=NULL, tenant=NULL, application=NULL "
            "WHERE fingerprint=? AND tenant=? AND application=? AND payload IS NOT NULL",
            (fingerprint, tenant, application),
        )
        if result.rowcount != 1:
            raise ValueError("No matching scoped artifact")
        _invalidate(root)
