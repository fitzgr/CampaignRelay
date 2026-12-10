"""Route-aware gateway and credential-free worker for one discoverability slot."""

from datetime import datetime, timezone
import gzip
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import socket
import ssl
import subprocess
import sys
from time import monotonic
from urllib.parse import urljoin
import zlib

from gateway import public_endpoints

HOSTS = {"dev": "dev.brushbeats.ca", "prod": "brushbeats.ca"}
PATHS = ("/", "/robots.txt", "/sitemap.xml", "/llms.txt", "/.well-known/ard.json")
REDIRECTS = {301, 302, 303, 307, 308}
BUDGET, REQUEST_SECONDS, SLOT_SECONDS = 5, 10, 60
BODY_LIMIT = 512 * 1024
WIRE_LIMIT = 6 * BODY_LIMIT + 16384
BIND = "172.30.248.2"
PORT = 8080


def utc():
    return datetime.now(timezone.utc).isoformat()


def redirect_path(host, path, location):
    origin = f"https://{host}"
    if (not location or not location.isascii() or any(char in location for char in "\\?#")
            or any(ord(char) < 33 or ord(char) == 127 for char in location)):
        return None
    target = urljoin(origin + path, location)
    return next((allowed for allowed in PATHS if target == origin + allowed), None)


class CheckedHTTPS(HTTPSConnection):
    def connect(self):
        # Validate the complete DNS answer before opening any socket. Use one
        # checked address and preserve hostname verification and SNI.
        family, kind, protocol, _, address = public_endpoints(self.host)[0]
        raw = socket.socket(family, kind, protocol)
        try:
            raw.settimeout(self.timeout)
            raw.connect(address)
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except (OSError, ValueError):
            raw.close()
            raise


def decode_body(response):
    encoding = (response.getheader("Content-Encoding") or "identity").strip().lower()
    if encoding not in {"identity", "gzip"}:
        raise ValueError("unsupported_encoding")
    encoded = response.read(BODY_LIMIT + 1)
    if len(encoded) > BODY_LIMIT:
        raise ValueError("body_limit")
    if encoding == "gzip":
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(encoded)) as stream:
                encoded = stream.read(BODY_LIMIT + 1)
        except (OSError, EOFError, zlib.error) as error:
            raise ValueError("invalid_encoding") from error
    if len(encoded) > BODY_LIMIT:
        raise ValueError("body_limit")
    try:
        return encoded.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("invalid_utf8") from error


def fetch(slot, path):
    if slot not in HOSTS or path not in PATHS:
        raise ValueError("scope")
    connection = CheckedHTTPS(HOSTS[slot], 443, timeout=REQUEST_SECONDS, context=ssl.create_default_context())
    try:
        connection.request("GET", path, headers={
            "Accept": "*/*", "Accept-Encoding": "identity", "Connection": "close",
            "User-Agent": "CampaignRelay-Discoverability/0.9",
        })
        response = connection.getresponse()
        locations = response.headers.get_all("Location", [])
        result = {"status": response.status, "type": response.getheader("Content-Type", "")[:512],
                  "receivedAt": utc()}
        if response.status in REDIRECTS:
            if len(locations) == 1:
                result["location"] = locations[0][:2048]
            if len(locations) != 1 or len(locations[0]) > 2048:
                result["error"] = "invalid_redirect"
        elif response.status == 200:
            try:
                result["body"] = decode_body(response)
            except ValueError as error:
                result["error"] = str(error)
        return result
    finally:
        connection.close()


def fixture(slot, path):
    host = HOSTS[slot]
    status, media, body = {
        "/": (200, "text/html", '<head><link rel="ard" href="/outside.json"></head>'),
        "/robots.txt": (200, "text/plain", (
            "# BEGIN Cloudflare Managed content\nUser-agent: *\n"
            + ("Disallow: /\n" if slot == "dev" else "Allow: /\n")
            + "Content-Signal: ai-train=no\n# END Cloudflare Managed content\n"
            + ("" if slot == "dev" else "User-agent: GPTBot\nDisallow: /\n")
            + f"Sitemap: https://{host}/sitemap.xml\n"
        )),
        "/sitemap.xml": (403, "text/plain", "") if slot == "dev" else (200, "application/xml", "<urlset>"),
        "/llms.txt": (404, "text/plain", ""),
        "/.well-known/ard.json": (404, "text/plain", "") if slot == "dev"
        else (200, "application/json", "<!DOCTYPE html><html><div id='app'></div></html>"),
    }[path]
    return {"status": status, "type": media, "body": body, "receivedAt": utc()}


class RouteGateway(BaseHTTPRequestHandler):
    timeout = REQUEST_SECONDS

    def log_message(self, *_args):
        pass

    def do_GET(self):
        slot = self.server.slot
        if (self.path not in PATHS or self.requestline != f"GET {self.path} HTTP/1.1"
                or self.headers.get_all("Host", []) != [self.server.authority]):
            self.send_error(403)
            return
        now = monotonic()
        if self.server.started is None:
            self.server.started = now
        remaining = min(SLOT_SECONDS - (now - self.server.started),
                        self.server.expiry - datetime.now(timezone.utc).timestamp())
        if self.server.used >= BUDGET or remaining <= 0:
            self.send_error(429)
            return
        self.server.used += 1
        try:
            if self.server.offline:
                result = self.server.fixture(slot, self.path)
            else:
                completed = subprocess.run(
                    [sys.executable, "-B", "-c", "from discoverability_runtime import fetch_child; fetch_child()",
                     slot, self.path], cwd=Path(__file__).resolve().parent, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
                    timeout=min(REQUEST_SECONDS, remaining),
                )
                result = json.loads(completed.stdout)
        except subprocess.TimeoutExpired:
            result = {"error": "request_timeout"}
        except (OSError, subprocess.SubprocessError, ValueError):
            result = {"error": "gateway_failure"}
        body = json.dumps(result, ensure_ascii=True).encode("ascii")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def gateway(address, slot, offline, expiry, authority=None, stub=fixture):
    server = HTTPServer(address, RouteGateway)
    server.slot, server.offline, server.expiry = slot, offline, expiry
    server.authority = authority or f"{BIND}:{PORT}"
    server.fixture, server.used, server.started = stub, 0, None
    return server


def receipt(address, path, timeout):
    client = HTTPConnection(*address, timeout=timeout)
    try:
        client.request("GET", path)
        response = client.getresponse()
        if response.status != 200:
            return {"error": "gateway_denied"}
        raw = response.read(WIRE_LIMIT + 1)
        if len(raw) > WIRE_LIMIT:
            return {"error": "gateway_response_limit"}
        return json.loads(raw)
    finally:
        client.close()


def collect(slot, get):
    end = monotonic() + SLOT_SECONDS
    responses, dispatches = {}, []
    stop = None
    for start in PATHS:
        path, chain = start, set()
        if path in responses:
            continue
        while True:
            if path in chain:
                stop = "redirect_cycle"
                break
            chain.add(path)
            remaining = end - monotonic()
            if remaining <= 0 or len(dispatches) >= BUDGET:
                stop = "slot_limit" if remaining <= 0 else "request_budget"
                break
            # Count attempted dispatches including timeouts and redirected requests.
            dispatches.append(path)
            try:
                result = get(path, min(remaining, REQUEST_SECONDS + 0.5))
            except (OSError, HTTPException, ValueError):
                result = {"error": "worker_transport"}
            responses[path] = result
            if result.get("error") in {"scope_failure", "gateway_denied", "gateway_failure",
                                       "gateway_response_limit", "worker_transport", "invalid_redirect"}:
                stop = result["error"]
                break
            if result.get("status") not in REDIRECTS:
                break
            target = redirect_path(HOSTS[slot], path, result.get("location"))
            if target is None:
                stop = "redirect_out_of_scope"
                break
            if target in chain:
                stop = "redirect_cycle"
                break
            if target in responses:
                break
            path = target
        if stop:
            break
    return {"slot": slot, "responses": responses, "dispatches": dispatches, "stop": stop}


def check_network():
    routes = Path("/proc/net/route").read_text().splitlines()[1:]
    if any(line.split()[1] == "00000000" for line in routes):
        raise ValueError("Worker has an IPv4 default route")
    routes6 = Path("/proc/net/ipv6_route").read_text().splitlines()
    if any(fields[0] == "0" * 32 and fields[1] == "00" and fields[-1] != "lo"
           for fields in map(str.split, routes6)):
        raise ValueError("Worker has an IPv6 default route")
    if receipt((BIND, PORT), "/unapproved", 2) != {"error": "gateway_denied"}:
        raise ValueError("Gateway route rejection failed")


def fetch_child():
    slot, path = sys.argv[1:]
    try:
        result = fetch(slot, path)
    except (ValueError, ssl.SSLError):
        result = {"error": "scope_failure"}
    except (OSError, HTTPException, IndexError):
        result = {"error": "transport_unavailable"}
    print(json.dumps(result))


def main():
    action, slot, *args = sys.argv[1:]
    if slot not in HOSTS:
        raise ValueError("Unknown slot")
    if action == "gateway" and len(args) == 2 and args[0] in {"fixture", "live"}:
        with gateway((BIND, PORT), slot, args[0] == "fixture", float(args[1])) as server:
            server.serve_forever()
    elif action == "worker" and not args:
        check_network()
        print(json.dumps(collect(slot, lambda path, timeout: receipt((BIND, PORT), path, timeout))))
    else:
        raise ValueError("Invalid runtime arguments")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Discoverability container stopped at a safety or runtime check.")
