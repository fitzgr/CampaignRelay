from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from google.auth import crypt, jwt
import pytest

from campaignrelay import build_info, pilot
from campaignrelay import app as app_module

AUDIENCE = "/projects/123/locations/us-central1/services/campaignrelay-ci"
SUBJECT = "accounts.google.com:123"
BASE = "/api/analytics/brushbeats/development"
SHA = "abc1234" + "d" * 33


def write_text(path: Path, data: str) -> None:
    path.write_text(data, encoding="utf-8")


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), "-c", "user.email=ci@example.invalid",
         "-c", "user.name=Test", *args],
        encoding="utf-8", stderr=subprocess.DEVNULL,
    ).strip()


def test_git_build_provenance_and_release_histories(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    git(tmp_path, "init", "-b", "develop")
    write_text(tmp_path / "pyproject.toml", '[project]\nversion = "0.4.0.dev0"\n')
    write_text(tmp_path / "CHANGELOG.md", "# Changelog\n\n## v0.4.0 — development\n")
    write_text(tmp_path / "releases.json", json.dumps([
        {"version": "v0.2.0", "date": "2026-12-04", "commit": SHA, "description": "Approved onboarding"},
    ]))
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "Test exact revision")
    revision = git(tmp_path, "rev-parse", "HEAD")

    local = build_info.source_build(tmp_path, "local")
    assert local["environment"] == "LOCAL"
    assert local["branch"] == "develop"
    assert local["commit"] == revision and local["dirty"] is False
    assert "(America/Toronto)" in local["built_at"]

    monkeypatch.setenv("CF_PAGES_BRANCH", "develop")
    monkeypatch.setenv("CF_PAGES_COMMIT_SHA", revision)
    dev = build_info.source_build(tmp_path, "cloudflare")
    assert dev["environment"] == "DEV" and dev["commit"] == revision
    assert f"/commit/{revision}" in build_info.build_header(dev, "DEMO DATA", "./history.html")
    assert "<code" in build_info.build_header(dev, "DEMO DATA", "./history.html")
    entries = build_info.history(tmp_path, dev)
    assert entries["development"][0]["commit"] == revision
    assert entries["development"][0]["description"] == "Test exact revision"
    html = build_info.history_page(dev, entries, home="./", header="")
    assert "Development history" in html and "Production releases" in html
    assert "v0.4.0" in html and "/commit/" + SHA in html

    git(tmp_path, "checkout", "-b", "main")
    monkeypatch.setenv("GITHUB_REF_NAME", "main")
    monkeypatch.setenv("GITHUB_SHA", revision)
    prod = build_info.source_build(tmp_path, "github")
    assert prod["environment"] == "PROD" and prod["branch"] == "main"
    assert not build_info.history(tmp_path, prod)["development"]
    monkeypatch.setenv("GITHUB_SHA", SHA)
    unknown = build_info.source_build(tmp_path, "github")
    assert unknown["commit"] == unknown["branch"] == unknown["built_at"] == "UNKNOWN"
    assert "/commit/" not in build_info.build_header(unknown, "DEMO DATA", "./history.html")
    write_text(tmp_path / "local.txt", "Uncommitted work")
    assert build_info.source_build(tmp_path, "local")["dirty"] is True
    assert build_info.source_build(tmp_path, "cloudflare")["commit"] == "UNKNOWN"


@pytest.fixture
def pilot_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    monkeypatch.setenv("CAMPAIGNRELAY_RUNTIME", "pilot")
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_MODE", "fixture")
    monkeypatch.setenv("CAMPAIGNRELAY_IAP_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("CAMPAIGNRELAY_IAP_SUBJECT", SUBJECT)
    monkeypatch.delenv("CAMPAIGNRELAY_IAP_REVOKED_BEFORE", raising=False)
    monkeypatch.setenv("CAMPAIGNRELAY_WEB_ARTIFACT", str(tmp_path))
    monkeypatch.setenv("CAMPAIGNRELAY_BACKEND_BUILD", str(tmp_path / "backend.json"))
    monkeypatch.setattr(app_module, "pilot_limit", pilot.PilotLimit())
    base = {"environment": "DEV", "branch": "develop", "commit": SHA, "dirty": False,
            "built_at": "2026-12-05 08:00:00 EST (America/Toronto)"}
    write_text(tmp_path / "build.json", json.dumps({**base, "version": "v0.4.0-dev"}))
    write_text(tmp_path / "backend.json", json.dumps(
        {**base, "version": "v0.5.0-dev", "commit": "e" * 40, "private": "excluded"}
    ))
    write_text(tmp_path / "history.json", '{"development": [], "production": []}')
    write_text(tmp_path / "index.html", "<body>Fixture frontend</body>")
    write_text(tmp_path / "history.html", "<body>Fixture history</body>")
    for script in (
        "onboarding.js", "campaign.js", "ads.js", "advertising-ui.js", "marketing.js", "marketing-ui.js", "organic.js"
    ):
        write_text(tmp_path / script, "")

    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    signer = crypt.ES256Signer(private_key, key_id="test")
    monkeypatch.setattr(pilot, "_certificates", lambda _: {"test": public_key})
    issued = int(time.time()) - 10

    def headers(**overrides: object) -> dict[str, str]:
        payload = {"iss": pilot.ISSUER, "aud": AUDIENCE, "sub": SUBJECT, "iat": issued,
                   "exp": issued + 600, **overrides}
        assertion = jwt.encode(signer, payload).decode()
        return {"X-Goog-IAP-JWT-Assertion": assertion}

    return SimpleNamespace(client=TestClient(app_module.app), headers=headers, issued=issued)


def test_pilot_identity_expiration_revocation_and_binding(
    pilot_app: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    client, headers = pilot_app.client, pilot_app.headers
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
    assert client.get("/analytics").status_code == 401
    assert client.get("/analytics", headers={"X-Goog-Authenticated-User-Email": "spoof@example.invalid"}).status_code == 401
    for invalid in ({"sub": "other"}, {"aud": AUDIENCE + "-other"},
                    {"iss": "wrong"}, {"exp": pilot_app.issued}):
        assert client.get("/analytics", headers=headers(**invalid)).status_code == 401
    assert client.get(f"{BASE}/report", headers=headers()).json()["state"] == "DEMO DATA"
    assert client.get(f"{BASE}/connection", headers=headers()).json()["state"] == "DISCONNECTED"
    for path in ("/api/analytics/brushbeats/production/report",
                 "/api/analytics/other/development/report", "/api/workspaces/unrelated/report",
                 "/demo/backend.json", f"{BASE}/report?property_id=543948567",
                 f"{BASE}/report?stream_id=999"):
        assert client.get(path, headers=headers()).status_code == 403
    assert client.post(f"{BASE}/report", headers=headers()).status_code == 400
    assert client.get(f"{BASE}/report", headers=headers(), params={"q": "x" * 1025}).status_code == 400
    assert client.get(f"{BASE}/report", headers={**headers(), "Sec-Fetch-Site": "cross-site"}).status_code == 403
    monkeypatch.setenv("CAMPAIGNRELAY_IAP_REVOKED_BEFORE", str(pilot_app.issued + 1))
    assert client.get("/analytics", headers=headers()).status_code == 401
    monkeypatch.setenv("CAMPAIGNRELAY_IAP_SUBJECT", "disabled")
    assert client.get("/analytics", headers=headers()).status_code == 401
    assert "pilot_access decision=denied" in caplog.text
    assert SUBJECT not in caplog.text and "spoof@" not in caplog.text


def test_metadata_identity_and_hosted_live_default(pilot_app: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> None:
    client, headers = pilot_app.client, pilot_app.headers
    response = client.get("/api/build")
    assert response.json()["frontend"]["version"] == "v0.4.0-dev"
    assert response.json()["backend"]["version"] == "v0.5.0-dev"
    assert "excluded" not in response.text
    page = client.get("/analytics", headers=headers())
    assert page.status_code == 200 and page.headers["Cache-Control"] == "no-store"
    assert all(text in page.text for text in ("CampaignRelay frontend", "CampaignRelay backend",
                                              "v0.4.0-dev", "v0.5.0-dev", "DEMO DATA"))
    assert client.get("/demo/", headers=headers()).status_code == 200
    assert client.get("/history", headers=headers()).status_code == 200
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_MODE", "live")
    assert client.get("/ready").status_code == 503
    assert client.get(f"{BASE}/report", headers=headers()).status_code == 503


def test_pilot_scope_denials_log_only_fixed_categories(
    pilot_app: SimpleNamespace, caplog: pytest.LogCaptureFixture,
) -> None:
    client, headers = pilot_app.client, pilot_app.headers
    for path, extra, reason in (
        ("/api/analytics/private-workspace/development/connection", {}, "application"),
        ("/api/analytics/brushbeats/production/connection", {}, "environment"),
        (f"{BASE}/connection?stream_id=999001", {}, "stream"),
        (f"{BASE}/connection?property_id=999002", {}, "property"),
        (f"{BASE}/connection", {"Sec-Fetch-Site": "cross-site", "Origin": "https://private.invalid"}, "cross_site"),
    ):
        caplog.clear()
        assert client.get(path, headers={**headers(), **extra}).status_code == 403
        assert [record.getMessage() for record in caplog.records if "decision=denied" in record.getMessage()] == [
            f"pilot_access decision=denied reason={reason}",
        ]
        for value in ("private-workspace", "private.invalid", "999001", "999002", SUBJECT):
            assert value not in caplog.text


def test_growth_pilot_boundary_and_fixture(pilot_app: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> None:
    client, headers = pilot_app.client, pilot_app.headers
    assert client.get("/growth").status_code == 401
    assert client.get("/growth", headers=headers(exp=pilot_app.issued)).status_code == 401
    assert client.get("/growth", headers={**headers(), "Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.get("/growth/production", headers=headers()).status_code == 403
    page = client.get("/growth?days=30", headers=headers())
    assert page.status_code == 200 and page.headers["Cache-Control"] == "no-store"
    assert all(text in page.text for text in ("DEMO DATA", "Growth Intelligence", "Advertising Readiness",
                                              "v0.4.0-dev", "v0.5.0-dev"))
    monkeypatch.setattr(app_module, "pilot_limit", pilot.PilotLimit(requests=1))
    assert client.get("/growth", headers=headers()).status_code == 200
    assert client.get("/growth", headers=headers()).status_code == 429


def test_pilot_request_admission_limit(pilot_app: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_module, "pilot_limit", pilot.PilotLimit(requests=1, parallel=1))
    assert pilot_app.client.get(f"{BASE}/report", headers=pilot_app.headers()).status_code == 200
    assert pilot_app.client.get(f"{BASE}/report", headers=pilot_app.headers()).status_code == 429


def test_styled_fixture_dashboard_keeps_scope_and_report_navigation(
    pilot_app: SimpleNamespace,
) -> None:
    client, headers = pilot_app.client, pilot_app.headers
    for days in (1, 7, 30):
        page = client.get(f"/analytics?days={days}", headers=headers())
        assert page.status_code == 200
        assert "style-src 'self' 'unsafe-inline'" in page.headers["Content-Security-Policy"]
        assert "<style>" in page.text and ".analytics-shell" in page.text
        assert f"href='?days={days}' aria-current='page'" in page.text
        assert "DEMO DATA" in page.text and "DISCONNECTED" in page.text
        assert "Live GA4 is disabled on this server" in page.text
        assert "Synthetic workspace" in page.text and "Build history" in page.text
        assert "class='analytics-metrics'" not in page.text


def test_iap_return_navigation_keeps_api_same_origin(pilot_app: SimpleNamespace) -> None:
    client = pilot_app.client
    navigation = {
        "Sec-Fetch-Site": "cross-site",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "document",
    }
    assert client.get("/analytics", headers=navigation).status_code == 401
    signed_navigation = {**navigation, **pilot_app.headers()}
    landing = client.get("/", headers=signed_navigation, follow_redirects=False)
    assert landing.status_code == 307 and landing.headers["location"] == "/analytics"
    dashboard = client.get("/analytics", headers=signed_navigation)
    assert dashboard.status_code == 200
    assert 'href="/analytics" aria-current="page">Pilot analytics' in dashboard.text
    assert 'href="/demo/">Synthetic workspace' in dashboard.text
    assert "DEMO DATA" in dashboard.text
    assert client.get(f"{BASE}/report", headers=signed_navigation).status_code == 403
    assert client.get("/analytics", headers={
        **signed_navigation, "Sec-Fetch-Dest": "iframe",
    }).status_code == 403


def test_hosted_demo_and_analytics_keep_independent_authorization(
    pilot_app: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from campaignrelay import analytics
    from campaignrelay.live_ga4 import (
        LIVE_PROJECT, LIVE_READER_IDENTITY, LIVE_RUNTIME_IDENTITY, LiveGA4Error,
    )

    class FailedGA4:
        def fetch_dashboard(self, **kwargs: object) -> None:
            raise LiveGA4Error("unavailable", "Mock failure")

    monkeypatch.setattr(analytics, "LiveGA4Dev", FailedGA4)
    client, headers = pilot_app.client, pilot_app.headers()
    static_demo = (build_info.ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    write_text(app_module.artifact_directory() / "index.html", static_demo)
    demo = client.get("/demo/", headers=headers)
    assert demo.status_code == 200
    assert 'href="/demo/" aria-current="page">Synthetic workspace' in demo.text
    assert 'href="/analytics">Pilot analytics' in demo.text
    assert "The pilot uses its server-side BrushBeats development binding" in demo.text
    assert "Discover demo properties" in demo.text and "New application" in demo.text
    script = static_demo.split("<script>", 1)[1].split("</script>", 1)[0]
    digest = b64encode(sha256(script.encode()).digest()).decode()
    assert f"'sha256-{digest}'" in demo.headers["Content-Security-Policy"]
    assert "connect-src 'self'" in demo.headers["Content-Security-Policy"]
    assert "no-store" in demo.headers["Cache-Control"]
    for script in ("campaign.js", "ads.js", "advertising-ui.js", "marketing.js", "marketing-ui.js", "organic.js"):
        assert f'<script src="{script}">' in demo.text
        assert client.get(f"/demo/{script}").status_code == 401
        asset = client.get(f"/demo/{script}", headers=headers)
        assert asset.status_code == 200
        assert asset.headers["Content-Type"].startswith("text/javascript")
        assert asset.headers["Cache-Control"] == "no-store"

    assert client.get(f"{BASE}/report", headers=headers).json()["state"] == "DEMO DATA"
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_MODE", "live")
    assert client.get(f"{BASE}/report", headers=headers).status_code == 503
    # A configured switch is insufficient until identity and quota settings match.
    monkeypatch.setenv("CAMPAIGNRELAY_PILOT_LIVE", "enabled")
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", "fixture.invalid")
    assert client.get(f"{BASE}/report", headers=headers).status_code == 503
    monkeypatch.setenv("K_SERVICE", LIVE_PROJECT)
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_RUNTIME_IDENTITY", LIVE_RUNTIME_IDENTITY)
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", LIVE_READER_IDENTITY)
    monkeypatch.setenv("CAMPAIGNRELAY_GA4_QUOTA_PROJECT", LIVE_PROJECT)
    assert client.get(f"{BASE}/report?stream_id=999", headers=headers).status_code == 403
    assert client.get(f"{BASE}/report", headers=headers).json()["state"] == "DISCONNECTED"
    assert "DEMO DATA" in client.get("/demo/", headers=headers).text
