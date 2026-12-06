"""Run the isolated Lighthouse fixture pair, or the separately approved public pair."""

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from campaignrelay.site_health import summarize_lighthouse  # noqa: E402

VERSION = "13.0.0"
PUBLIC = "https://brushbeats.ca/"
FIXTURE = "http://127.0.0.1:8098/fixture.html"
FIXTURE_REDIRECT = "http://127.0.0.1:8098/redirect"
BLOCKED_DESTINATION = "https://redirect.invalid/"
FLAGS = (
    "--headless --no-sandbox --disable-background-networking --disable-quic "
    "--disable-http2 --disable-extensions --disable-sync "
    "--proxy-server=http://172.30.247.2:8080 --proxy-bypass-list=<-loopback> "
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 172.30.247.2"
)


def check_fixture(artifact, report):
    requests = artifact["audits"]["network-requests"]["details"]["items"]
    responses = {(item.get("url"), item.get("statusCode")) for item in requests}
    if (FIXTURE_REDIRECT, 302) not in responses or (BLOCKED_DESTINATION, -1) not in responses:
        raise ValueError("The fixture did not demonstrate a blocked redirect")
    if any(url == BLOCKED_DESTINATION and code != -1 for url, code in responses):
        raise ValueError("The redirected origin received a response")
    if not {"label", "document-title"} <= {finding.audit for finding in report.findings}:
        raise ValueError("Expected sanitized fixture findings are missing")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="Fetch and build local audit images only")
    mode.add_argument("--execute-approved-public", action="store_true", help="Requires separate owner approval")
    args = parser.parse_args()
    public = args.execute_approved_public
    target = PUBLIC if public else FIXTURE
    store = ROOT / ".tokens" / "lighthouse"
    if store.resolve() != store:
        parser.error("Audit storage must be local ignored storage without symlinks")
    store.mkdir(parents=True, exist_ok=True)
    if public and not (store / "fixture-passed").is_file():
        parser.error("Complete the isolated fixture pair first")
    if public and (store / "public-attempt").exists():
        parser.error("The public audit allowance has already been claimed")
    output = Path(tempfile.mkdtemp(prefix="public-" if public else "fixture-", dir=store))
    # The audit container runs as an unprivileged user with a dedicated output mount.
    output.chmod(0o777)
    config = ROOT / "scripts" / "lighthouse-audit"
    compose = ["docker", "compose", "-p", f"campaignrelay-lh-{output.name.lower()}",
               "-f", str(config / "compose.yaml")]
    if public:
        compose.extend(["-f", str(config / "public.yaml")])
    env = os.environ | {"AUDIT_MODE": "public" if public else "fixture", "AUDIT_OUTPUT": str(output)}

    def run(*command, timeout=180):
        subprocess.run([*compose, *command], env=env, check=True, timeout=timeout)

    try:
        if args.prepare:
            run("pull", "gateway", timeout=600)
            run("build", "audit", timeout=900)
            return 0
        run("up", "-d", "--wait", "--no-build", "--pull", "never", "gateway")
        run("run", "--rm", "--no-deps", "--pull", "never", "audit",
            "node", "/audit/check-network.mjs", "public" if public else "fixture")
        if public:
            (store / "public-attempt").touch(exist_ok=False)
        for device in ("mobile", "desktop"):
            artifact = f"{device}.json"
            preset = ["--preset=desktop"] if device == "desktop" else []
            run(
                "run", "--rm", "--no-deps", "--pull", "never", "audit",
                "lighthouse", target, *preset, "--quiet", "--no-enable-error-reporting",
                f"--chrome-flags={FLAGS}", "--output=json", f"--output-path=/reports/{artifact}",
            )
            raw = output / artifact
            if raw.stat().st_size > 20 * 1024 * 1024:
                raise ValueError("Artifact exceeds the report size limit")
            artifact_data = json.loads(raw.read_text(encoding="utf-8"))
            report = summarize_lighthouse(artifact_data, target, device, local_fixture=not public)
            if report.version != VERSION:
                raise ValueError("Unexpected Lighthouse version")
            if not public:
                check_fixture(artifact_data, report)
            (output / f"{device}-findings.json").write_text(
                json.dumps(asdict(report), indent=2) + "\n", encoding="utf-8",
            )
        if not public:
            (store / "fixture-passed").touch()
        print(f"Sanitized findings and raw reports saved under {output.relative_to(ROOT)}")
        return 0
    except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError):
        print("Audit setup or execution failed. Review local prerequisites and artifacts.", file=sys.stderr)
        return 2
    finally:
        if not args.prepare:
            try:
                run("down", "--remove-orphans", timeout=30)
            except (OSError, subprocess.SubprocessError):
                print("Compose cleanup could not be confirmed.", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
