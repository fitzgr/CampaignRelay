"""Verify Cloud Run IAP assertions and enforce the single-tenant pilot boundary."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
import logging
import os
import re
from threading import Lock
import time
from typing import Any
from urllib.request import urlopen

from google.auth import jwt

from campaignrelay.build_info import DEMO_SCRIPTS

CERTIFICATE_URL = "https://www.gstatic.com/iap/verify/public_key"
ISSUER = "https://cloud.google.com/iap"
BINDING = ("brushbeats", "brushbeats", "development")
AUDIT = logging.getLogger("uvicorn.error.campaignrelay.audit")
_ALLOWED_DIAGNOSTICS = frozenset({"connection", "report", "realtime"})
PAGES = frozenset({
    "/", "/analytics", "/growth", "/history", "/demo/", "/demo/index.html", "/demo/history.html", "/demo/growth.html",
})
DEMO_ASSETS = frozenset({"/demo/build.json", *(f"/demo/{script}" for script in DEMO_SCRIPTS)})
_assertion = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){2}")


@dataclass(frozen=True)
class PilotConfig:
    audience: str
    subject: str
    revoked_before: int

    @classmethod
    def load(cls) -> PilotConfig:
        audience = os.getenv("CAMPAIGNRELAY_IAP_AUDIENCE", "")
        subject = os.getenv("CAMPAIGNRELAY_IAP_SUBJECT", "")
        cutoff = os.getenv("CAMPAIGNRELAY_IAP_REVOKED_BEFORE", "0")
        if (
            not re.fullmatch(r"/projects/\d+/locations/[a-z0-9-]+/services/[a-z0-9-]+", audience)
            or not re.fullmatch(r"(?:accounts\.google\.com:)?[A-Za-z0-9_-]{1,160}", subject)
            or not re.fullmatch(r"[0-9]{1,12}", cutoff)
        ):
            raise ValueError("Invalid pilot identity configuration")
        return cls(audience, subject, int(cutoff))


@lru_cache(maxsize=1)
def _certificates(period: int) -> dict[str, str]:
    with urlopen(CERTIFICATE_URL, timeout=3) as response:
        data = json.loads(response.read(65536))
    if not isinstance(data, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in data.items()
    ):
        raise ValueError("Invalid IAP public keys")
    return data


def iap_claims(assertion: str, audience: str) -> dict[str, Any]:
    keys = _certificates(int(time.monotonic()) // 300)
    return dict(jwt.decode(assertion, certs=keys, audience=audience))  # type: ignore[no-untyped-call]


def permitted(assertion: str, config: PilotConfig) -> bool:
    if len(assertion) > 8192 or not _assertion.fullmatch(assertion):
        return False
    try:
        claims = iap_claims(assertion, config.audience)
        issued, expires = claims.get("iat"), claims.get("exp")
        now = time.time()
        return (
            claims.get("iss") == ISSUER and claims.get("sub") == config.subject
            and type(issued) is int and type(expires) is int
            and config.revoked_before <= issued <= now < expires
            and expires - issued <= 660
        )
    except (OSError, ValueError, TypeError, KeyError):
        return False


def route_denial(path: str) -> str | None:
    segments = path.strip("/").split("/")
    if segments[:2] == ["api", "analytics"]:
        if len(segments) != 5 or segments[4] not in _ALLOWED_DIAGNOSTICS:
            return "route"
        if segments[2] != BINDING[1]:
            return "application"
        if segments[3] != BINDING[2]:
            return "environment"
        return None
    return None if path in PAGES or path in DEMO_ASSETS else "route"


class PilotLimit:
    """Per-instance admission control for the one authorized pilot identity."""

    def __init__(self, requests: int = 20, parallel: int = 2) -> None:
        self.requests = requests
        self.parallel = parallel
        self._lock = Lock()
        self._active = 0
        self._started: list[float] = []

    def acquire(self) -> bool:
        with self._lock:
            now = time.monotonic()
            self._started = [start for start in self._started if now - start < 60]
            if self._active >= self.parallel or len(self._started) >= self.requests:
                return False
            self._started.append(now)
            self._active += 1
            return True

    def release(self) -> None:
        with self._lock:
            self._active -= 1
