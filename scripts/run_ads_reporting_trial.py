"""Stage D operator runner. Default is offline config validation."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
from importlib.metadata import version
import json
import logging
from pathlib import Path
import re
import sys
from time import perf_counter
from typing import Any
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from campaignrelay.ads_reporting import AdsReportingTrial, ReportingBinding  # noqa: E402
from campaignrelay.ads_trial import API_VERSION, AdsScope  # noqa: E402


def _configuration(path: Path) -> tuple[dict[str, Any], ReportingBinding]:
    root = Path(__file__).resolve().parents[1]
    if path.resolve() != root / ".tokens" / "ads-stage-d" / "config.json":
        raise ValueError("Use the ignored Stage D configuration path")
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if (
        config["reference_application"] != "BrushBeats"
        or config["api_version"] != API_VERSION
        or config["project_id"] != "campaignrelay-ads-reporting-trial"
        or config["reader"] != f"campaignrelay-ads-reporting-reader@{config['project_id']}.iam.gserviceaccount.com"
        or not re.fullmatch(r"[^@\s]+@[^@\s]+", config["source_principal"])
    ):
        raise ValueError("Stage D configuration did not match the approved shape")
    scope = AdsScope(config["tenant"], config["application"], config["environment"])
    binding = ReportingBinding(
        scope, config["customer_id"], config["campaign_id"], config["currency"],
        config["time_zone"], date.fromisoformat(config["start"]), date.fromisoformat(config["end"]),
        datetime.fromisoformat(config["expires"]),
    )
    return config, binding


def _execute(path: Path, config: dict[str, Any], binding: ReportingBinding) -> int:
    now = datetime.now(timezone.utc)
    if (
        config.get("execution_approved") is not True
        or not now < binding.expires <= now + timedelta(minutes=15)
        or binding.end >= now.astimezone(ZoneInfo(binding.time_zone)).date()
    ):
        raise ValueError("Approval or completed execution window missing")
    from google.ads.googleads.v26.services.services.google_ads_service import GoogleAdsServiceClient
    from google.ads.googleads.v26.services.services.google_ads_service.transports.grpc import (
        GoogleAdsServiceGrpcTransport,
    )
    from google.auth import impersonated_credentials
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    if version("google-ads") != "34.0.0":
        raise ValueError("Review the SDK pin before proceeding")
    with path.with_name("attempted").open("x", encoding="utf-8") as marker:
        marker.write("Stage D attempt consumed.\n")
    source_token = sys.stdin.readline(8192).strip()
    if not source_token:
        raise ValueError("Source credential required on stdin")
    target = config["reader"]
    impersonated = impersonated_credentials.Credentials(
        source_credentials=Credentials(source_token), target_principal=target,
        target_scopes=["https://www.googleapis.com/auth/adwords"], lifetime=300,
    )
    # Restrict the token exchange to a single request to the intended reader.
    request = Request()
    original = request.session.request

    def no_redirect(*args: Any, **kwargs: Any) -> Any:
        return original(*args, **kwargs, allow_redirects=False)

    request.session.request = no_redirect
    exchanged = False

    def mint_once(*, url: str, method: str, headers: Any, body: bytes, **_: Any) -> Any:
        nonlocal exchanged
        expected = f"https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/{target}:generateAccessToken"
        if exchanged or url != expected or method != "POST":
            raise ValueError("Unexpected token exchange")
        exchanged = True
        return request(url, method, body, headers, timeout=10)

    try:
        impersonated.refresh(mint_once)
    finally:
        request.session.close()
    if not impersonated.token:
        raise ValueError("Reader token unavailable")
    channel = GoogleAdsServiceGrpcTransport.create_channel(
        host=GoogleAdsServiceClient.DEFAULT_ENDPOINT,
        credentials=Credentials(impersonated.token, expiry=impersonated.expiry),
        options=[("grpc.enable_retries", 0)],
    )

    def current(scope: AdsScope) -> ReportingBinding | None:
        active, value = _configuration(path)
        return value if active.get("execution_approved") is True and scope == value.scope and active == config else None

    start = perf_counter()
    with GoogleAdsServiceClient(transport=GoogleAdsServiceGrpcTransport(channel=channel)) as service:
        result = AdsReportingTrial(binding, service.search, current, lambda: datetime.now(timezone.utc)).report(binding.scope)
    print(json.dumps({"result": result.status, "attempts": result.attempts, "elapsed_ms": round((perf_counter() - start) * 1000, 1)}))
    return 0 if result.status in ("complete", "empty") else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        config, binding = _configuration(args.config)
        if not args.execute:
            print("Stage D configuration shape verified offline.")
            return 0
        return _execute(args.config, config, binding)
    except Exception:
        print("Stage D stopped at a local or credential precondition.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
