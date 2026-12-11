from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import gzip
import io
import os
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread
from unittest.mock import Mock

import pytest

from campaignrelay.private_evidence_files import parse_document, read_private

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_discoverability_pilot as pilot
import discoverability_runtime as runtime


@contextmanager
def local_gateway(slot, stub):
    with runtime.gateway(("127.0.0.1", 0), slot, True, pilot.now().timestamp() + 30,
                         authority=None, stub=stub) as gateway:
        address = gateway.server_address
        gateway.authority = f"{address[0]}:{address[1]}"
        thread = Thread(target=gateway.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield gateway, lambda path, timeout=2: runtime.receipt(address, path, timeout)
        finally:
            gateway.shutdown()
            thread.join()


@pytest.mark.parametrize("slot", ["dev", "prod"])
def test_fixture_gateway_capture_and_shared_advisor(slot, monkeypatch):
    monkeypatch.setattr(runtime, "fetch", Mock(side_effect=AssertionError("Fixture reached live transport")))
    started = pilot.now()
    with local_gateway(slot, runtime.fixture) as (gateway, receive):
        assert receive("/outside.json") == {"error": "gateway_denied"}
        assert gateway.used == 0
        raw = runtime.collect(slot, receive)
        assert gateway.used == 5
        assert receive("/") == {"error": "gateway_denied"}
    pilot.validate_capture(raw, slot, started, pilot.now())
    assert raw["dispatches"] == list(runtime.PATHS)
    assert all(pilot.instant(row["receivedAt"]) >= started for row in raw["responses"].values())
    report = pilot.assess_capture(raw, pilot.approval_template(slot, "a" * 40), offline=True)
    rows = {row["id"]: row for row in report["checks"]}
    assert rows["robots"]["status"] == "passed"
    assert "Managed block" in rows["robots"]["evidence"]
    assert rows["ard-link-0"]["status"] == "unavailable"
    assert rows["llms"]["status"] == "optional"
    assert report["evidence"][0]["scope"] == report["scope"]
    assert report["evidence"][0]["origin"] == "fixture"
    assert report["evidence"][0]["retrievedAt"] is not None
    if slot == "dev":
        assert rows["sitemap-0"]["status"] == "intentionally_blocked"
        assert rows["ai_search"]["status"] == "intentionally_blocked"
        assert not report["recommendations"]
    else:
        assert rows["sitemap-0"]["status"] == "failed"
        assert "SPA fallback" in rows["ard"]["detail"]
        assert report["recommendations"][0]["evidenceId"] in rows
        assert report["scope"]["environment"] == "production"


def test_approved_redirect_counts_against_gateway_budget():
    def redirect(slot, path):
        if path == "/":
            return {"status": 302, "location": "/robots.txt", "type": "", "receivedAt": runtime.utc()}
        return runtime.fixture(slot, path)

    with local_gateway("prod", redirect) as (gateway, receive):
        raw = runtime.collect("prod", receive)
        assert gateway.used == 5
        assert receive("/") == {"error": "gateway_denied"}
    assert raw["dispatches"] == list(runtime.PATHS)
    assert raw["responses"]["/"]["location"] == "/robots.txt"


@pytest.mark.parametrize("location", [
    "http://brushbeats.ca/robots.txt", "https://dev.brushbeats.ca/robots.txt",
    "https://127.0.0.1/robots.txt", "//169.254.169.254/robots.txt",
    "https://brushbeats.ca@evil.invalid/robots.txt", "/robots.txt?", "/robots.txt#",
    "/robots.txt?test=1", "/linked-manifest.json", "/robots.txt\\other",
])
def test_out_of_scope_redirect_stops_before_second_dispatch(location):
    def redirect(_slot, _path):
        return {"status": 302, "location": location, "type": "", "receivedAt": runtime.utc()}

    with local_gateway("prod", redirect) as (gateway, receive):
        raw = runtime.collect("prod", receive)
        assert gateway.used == 1
    assert raw["stop"] == "redirect_out_of_scope"
    assert raw["dispatches"] == ["/"]


def test_slot_clock_and_redirect_cycle_stop_without_dispatch(monkeypatch):
    redirect = Mock(return_value={"status": 302, "location": "/", "type": "", "receivedAt": runtime.utc()})
    assert runtime.collect("dev", redirect)["stop"] == "redirect_cycle"
    assert redirect.call_count == 1
    redirect.reset_mock()
    monkeypatch.setattr(runtime, "monotonic", Mock(side_effect=[100, 160]))
    assert runtime.collect("dev", redirect)["stop"] == "slot_limit"
    redirect.assert_not_called()


def test_gateway_kills_upstream_at_request_limit_without_retry(monkeypatch):
    child = Mock(side_effect=subprocess.TimeoutExpired("upstream", 10))
    monkeypatch.setattr(runtime.subprocess, "run", child)
    with local_gateway("dev", runtime.fixture) as (gateway, receive):
        gateway.offline = False
        assert receive("/") == {"error": "request_timeout"}
        assert gateway.used == 1
    child.assert_called_once()
    assert 0 < child.call_args.kwargs["timeout"] <= 10


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "100.64.0.1"])
def test_check_dns_before_dial(monkeypatch, address):
    answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in ("8.8.8.8", address)]
    lookup = Mock(return_value=answers)
    dial = Mock(side_effect=AssertionError("Dialed before validating every DNS answer"))
    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(socket, "socket", dial)
    with pytest.raises(ValueError, match="prohibited"):
        runtime.CheckedHTTPS("dev.brushbeats.ca").connect()
    lookup.assert_called_once_with("dev.brushbeats.ca", 443, type=socket.SOCK_STREAM)
    dial.assert_not_called()


def test_checked_socket_uses_numeric_address_and_tls_hostname(monkeypatch):
    address = ("8.8.8.8", 443)
    lookup = Mock(return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", address)])
    dial, context = Mock(), Mock()
    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(socket, "socket", Mock(return_value=dial))
    conn = runtime.CheckedHTTPS("brushbeats.ca")
    conn._context = context
    conn.connect()
    dial.connect.assert_called_once_with(address)
    context.wrap_socket.assert_called_once_with(dial, server_hostname="brushbeats.ca")
    lookup.assert_called_once()


@pytest.mark.parametrize("encoding", ["gzip", "identity"])
def test_response_limit_is_applied_to_decoded_body(encoding):
    body = b"x" * (runtime.BODY_LIMIT + 1)
    response = io.BytesIO(gzip.compress(body) if encoding == "gzip" else body)
    response.getheader = lambda _name: encoding
    with pytest.raises(ValueError, match="body_limit"):
        runtime.decode_body(response)


def test_approval_is_expiring_separate_and_exact():
    current = datetime(2026, 12, 10, tzinfo=timezone.utc)
    sha = "b" * 40
    template = pilot.approval_template("dev", sha)
    with pytest.raises(ValueError, match="Approval"):
        pilot.validate_approval(template, "dev", sha, current)
    grant = template | {"approved": True, "expires": (current + timedelta(minutes=10)).isoformat()}
    assert pilot.validate_approval(grant, "dev", sha, current) > current
    for changed in (grant | {"paths": ["/"]}, grant | {"revision": "c" * 40},
                    grant | {"expires": current.isoformat()}, grant | {"retention_days": 31}):
        with pytest.raises(ValueError):
            pilot.validate_approval(changed, "dev", sha, current)
    with pytest.raises(ValueError):
        pilot.validate_approval(grant, "prod", sha, current)


@pytest.mark.parametrize("exclusive", [False, True])
def test_write_private_creates_owner_only_file(tmp_path, exclusive):
    root = tmp_path / "private"
    pilot.private_directory(root)
    target = root / "synthetic.json"
    pilot.write_private(target, {"synthetic": True}, exclusive=exclusive)
    assert parse_document(read_private(target)) == {"synthetic": True}


def test_write_private_rejects_inherited_access_before_writing(tmp_path, monkeypatch):
    root = tmp_path / "private"
    pilot.private_directory(root)
    target = root / "synthetic.json"
    if os.name == "nt":
        subprocess.run(["icacls", str(root), "/grant", "*S-1-1-0:(OI)(IO)(R)"],
                       check=True, capture_output=True)
        error = subprocess.CalledProcessError
    else:
        create = os.open

        def open_broad_file(path, flags, mode):
            descriptor = create(path, flags, mode)
            Path(path).chmod(0o644)
            return descriptor

        monkeypatch.setattr(pilot.os, "open", open_broad_file)
        error = ValueError
    with pytest.raises(error):
        pilot.write_private(target, {"synthetic": True}, exclusive=True)
    assert target.read_bytes() == b""


def test_purge_removes_reports_at_expiry_and_preserves_attempt_markers(tmp_path):
    current = pilot.now()
    root = tmp_path / "private"
    pilot.private_directory(root)
    for slot, expiry in (("dev", current), ("prod", current + timedelta(days=1))):
        folder = root / slot
        pilot.private_directory(folder)
        pilot.write_private(folder / "report.json", {"retain_until": expiry.isoformat()}, exclusive=True)
        pilot.write_private(folder / "attempted.json", {"slot": slot}, exclusive=True)
    assert pilot.purge(root, current) == 1
    assert not (root / "dev" / "report.json").exists()
    assert (root / "dev" / "attempted.json").exists()
    assert (root / "prod" / "report.json").exists()
