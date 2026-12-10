"""Serve the offline fixture or tunnel HTTPS to the single approved origin."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
import select
import socket
import sys

HOST = "brushbeats.ca"
FIXTURE_URL = "http://127.0.0.1:8098/fixture.html"
BIND = "172.30.247.2"


def public_endpoints(host=HOST):
    endpoints = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    for _, _, _, _, address in endpoints:
        ip = ip_address(address[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved
                or getattr(ip, "ipv4_mapped", None)
                or getattr(ip, "sixtofour", None)
                or getattr(ip, "teredo", None)
                or (ip.version == 6 and address[3])):
            raise ValueError("DNS answer contains a prohibited address")
        # Require native global unicast IPv6, excluding translation prefixes.
        if ip.version == 6 and int(ip) >> 125 != 1:
            raise ValueError("DNS answer contains a prohibited IPv6 prefix")
    return endpoints


def connect_public():
    for family, kind, protocol, _, address in public_endpoints():
        upstream = socket.socket(family, kind, protocol)
        try:
            upstream.settimeout(5)
            upstream.connect(address)
            return upstream
        except OSError:
            upstream.close()
    raise OSError("No approved endpoint reachable")


class Gateway(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *_args):
        pass

    def do_GET(self):
        if self.server.fixture and self.path == FIXTURE_URL.replace("fixture.html", "redirect"):
            self.send_response(302)
            self.send_header("Location", "https://redirect.invalid/")
            self.end_headers()
            return
        if self.server.fixture and self.path == FIXTURE_URL:
            page = (
                b"<!doctype html><html lang=en><h1>Local audit fixture</h1><input>"
                b'<img src="/redirect" alt="" width="1" height="1"></html>'
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
        else:
            self.send_error(403)

    def do_CONNECT(self):
        if self.server.fixture or self.path != f"{HOST}:443":
            self.send_error(403)
            return
        try:
            upstream = connect_public()
        except (OSError, ValueError):
            self.send_error(502)
            return
        with upstream:
            self.send_response_only(200, "Connection established")
            self.end_headers()
            peers = {self.connection: upstream, upstream: self.connection}
            try:
                while ready := select.select(list(peers), [], [], 15)[0]:
                    for source in ready:
                        data = source.recv(65536)
                        if not data:
                            return
                        peers[source].sendall(data)
            except OSError:
                return


def server(address, *, fixture):
    listener = ThreadingHTTPServer(address, Gateway)
    listener.fixture = fixture
    return listener


if __name__ == "__main__":
    if sys.argv[1:] not in (["fixture"], ["public"]):
        raise SystemExit("Choose fixture or public mode")
    with server((BIND, 8080), fixture=sys.argv[1] == "fixture") as listener:
        listener.serve_forever()
