"""Exercise the gateway with local sockets and synthetic DNS responses."""

from contextlib import contextmanager
from http.client import HTTPConnection
import importlib.util
from pathlib import Path
import socket
from threading import Thread
from unittest.mock import Mock

import pytest

spec = importlib.util.spec_from_file_location(
    "lighthouse_gateway", Path(__file__).resolve().parents[1] / "scripts/lighthouse-audit/gateway.py",
)
assert spec is not None and spec.loader is not None
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)


@contextmanager
def listening(*, fixture):
    with gateway.server(("127.0.0.1", 0), fixture=fixture) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            client = HTTPConnection(*server.server_address, timeout=2)
            try:
                yield client
            finally:
                client.close()
        finally:
            server.shutdown()
            thread.join()


def status(client, method, target):
    client.request(method, target)
    response = client.getresponse()
    response.read()
    return response.status


def test_fixture_gateway_has_no_outbound_lookup(monkeypatch):
    def unexpected(*_args, **_kwargs):
        pytest.fail("Offline gateway attempted DNS")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected)
    with listening(fixture=True) as client:
        # Connect directly by numeric address without consulting the resolver.
        client.sock = socket.socket()
        client.sock.connect((client.host, client.port))
        assert status(client, "GET", gateway.FIXTURE_URL) == 200


@pytest.mark.parametrize("target", [
    "redirect.invalid:443", "brushbeats.ca:80", "brushbeats.ca.evil.invalid:443",
    "brushbeats.ca@127.0.0.1:443", "127.0.0.1:443", "[::1]:443",
])
def test_redirect_and_other_origins_are_rejected_before_dial(monkeypatch, target):
    def unexpected():
        pytest.fail("Gateway attempted to dial an unapproved authority")

    monkeypatch.setattr(gateway, "connect_public", unexpected)
    with listening(fixture=False) as client:
        assert status(client, "CONNECT", target) == 403


@pytest.mark.parametrize("blocked", [
    "127.0.0.1", "10.0.0.1", "169.254.169.254", "100.64.1.1", "224.0.0.1",
    "::1", "::ffff:8.8.8.8", "fc00::1", "fe80::1", "64:ff9b::a00:1", "2002:a00:1::",
])
def test_mixed_dns_answer_fails_before_opening_any_socket(monkeypatch, blocked):
    answers = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", (blocked, 443)),
    ]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_args, **_kwargs: answers)
    with pytest.raises(ValueError):
        gateway.connect_public()


def test_connect_uses_checked_numeric_address_without_resolving_again(monkeypatch):
    answer = ("8.8.8.8", 443)
    resolve = Mock(return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", answer)])
    connection = Mock()
    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(socket, "socket", Mock(return_value=connection))
    assert gateway.connect_public() is connection
    resolve.assert_called_once_with(gateway.HOST, 443, type=socket.SOCK_STREAM)
    connection.connect.assert_called_once_with(answer)


def test_approved_tunnel_passes_bytes_to_local_fixture(monkeypatch):
    upstream, fixture = socket.socketpair()
    monkeypatch.setattr(gateway, "connect_public", lambda: upstream)
    with fixture, listening(fixture=False) as client:
        fixture.settimeout(2)
        client.set_tunnel(gateway.HOST, 443)
        client.connect()
        client.sock.sendall(b"fixture request")
        assert fixture.recv(64) == b"fixture request"
        fixture.sendall(b"fixture response")
        assert client.sock.recv(64) == b"fixture response"
