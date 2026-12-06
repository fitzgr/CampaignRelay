"""Stage D operator runner. Default is offline config validation."""
from __future__ import annotations

import argparse
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from importlib.metadata import version
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter
from typing import Any, TextIO
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from campaignrelay.ads_reporting import AdsReportingTrial, Report, ReportingBinding  # noqa: E402
from campaignrelay.ads_trial import API_VERSION, AdsScope  # noqa: E402

PROJECT_ID = "campaignrelay-ads-reporting"
READER = f"campaignrelay-ads-reader@{PROJECT_ID}.iam.gserviceaccount.com"
SDK_VERSION = "34.0.0"


class UnverifiedTimeZone(ValueError):
    """The operator has not supplied the exact reporting time zone."""


def _configuration(path: Path) -> tuple[dict[str, Any], ReportingBinding]:
    root = Path(__file__).resolve().parents[1]
    if path.resolve() != root / ".tokens" / "ads-stage-d" / "config.json":
        raise ValueError("Use the ignored Stage D configuration path")
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if (
        config["reference_application"] != "BrushBeats"
        or config["api_version"] != API_VERSION
        or config["project_id"] != PROJECT_ID
        or config["reader"] != READER
        or not re.fullmatch(r"[^@\s]+@[^@\s]+", config["source_principal"])
    ):
        raise ValueError("Stage D configuration did not match the approved shape")
    if not config.get("time_zone"):
        raise UnverifiedTimeZone("Stage D requires the exact advertiser time zone.")
    scope = AdsScope(config["tenant"], config["application"], config["environment"])
    binding = ReportingBinding(
        scope, config["customer_id"], config["campaign_id"], config["currency"],
        config["time_zone"], date.fromisoformat(config["start"]), date.fromisoformat(config["end"]),
        datetime.fromisoformat(config["expires"]),
    )
    return config, binding


def _report_data(result: Report, binding: ReportingBinding, retrieved_at: datetime) -> dict[str, Any]:
    totals = result.totals
    return {
        "schema_version": 1,
        "provenance": {
            "provider": "Google Ads",
            "method": "GoogleAdsService.Search",
            "api_version": API_VERSION,
            "sdk_version": SDK_VERSION,
            "project_id": PROJECT_ID,
            "aggregation": "one campaign, unsegmented",
            "retrieved_at_utc": retrieved_at.isoformat(),
        },
        "scope": {
            "tenant": binding.scope.tenant,
            "application": binding.scope.application,
            "environment": binding.scope.environment,
            "customer_id": binding.customer_id,
            "campaign_id": binding.campaign_id,
        },
        "period": {"start": binding.start.isoformat(), "end": binding.end.isoformat(),
                   "time_zone": binding.time_zone, "inclusive": True},
        "currency": binding.currency,
        "status": result.status,
        "completeness": "aggregate_returned" if totals is not None else "no_aggregate_returned",
        "search_attempts": result.attempts,
        "metrics": {
            "impressions": totals.impressions if totals else None,
            "clicks": totals.clicks if totals else None,
            "cost_micros": totals.cost_micros if totals else None,
            "spend": format(Decimal(totals.cost_micros).scaleb(-6), "f") if totals else None,
            "conversions": totals.ads_conversions if totals else None,
            "ctr": totals.ctr if totals else None,
            "cpc": totals.average_cpc if totals else None,
            "cost_per_conversion": totals.cost_per_conversion if totals else None,
        },
    }


def _restrict_windows_report(path: Path) -> None:
    command = """
        $ErrorActionPreference = 'Stop'
        $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
        $acl = [System.Security.AccessControl.FileSecurity]::new()
        $acl.SetAccessRuleProtection($true, $false)
        $acl.SetAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new(
            $sid, 'FullControl', 'Allow'))
        [System.IO.File]::SetAccessControl($env:CAMPAIGNRELAY_REPORT_ACL_PATH, $acl)
    """
    subprocess.run(
        [str(Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
         "-NoProfile", "-NonInteractive", "-Command", command],
        env=os.environ | {"CAMPAIGNRELAY_REPORT_ACL_PATH": str(path)},
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        check=True, timeout=15,
    )


@contextmanager
def _private_report(config_path: Path) -> Iterator[TextIO]:
    path = config_path.resolve().with_name("report.json")
    expected = Path(__file__).resolve().parents[1] / ".tokens" / "ads-stage-d" / "report.json"
    if path != expected or path.resolve() != expected:
        raise ValueError("Use the fixed ignored Stage D report path")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    saved = False
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            if os.name == "nt":
                _restrict_windows_report(path)
            yield output
            written = output.tell() > 0
        saved = written
    finally:
        if not saved:
            path.unlink()


def _execute(path: Path, config: dict[str, Any], binding: ReportingBinding, *, write_report: bool = False) -> int:
    now = datetime.now(timezone.utc)
    if (
        config.get("execution_approved") is not True
        or not now < binding.expires <= now + timedelta(minutes=15)
        or binding.end >= now.astimezone(ZoneInfo(binding.time_zone)).date()
    ):
        raise ValueError("Approval or completed execution window missing")
    with _private_report(path) if write_report else nullcontext() as output:
        return _run_trial(path, config, binding, output)


def _run_trial(path: Path, config: dict[str, Any], binding: ReportingBinding, output: TextIO | None) -> int:
    from google.ads.googleads.v26.services.services.google_ads_service import GoogleAdsServiceClient
    from google.ads.googleads.v26.services.services.google_ads_service.transports.grpc import (
        GoogleAdsServiceGrpcTransport,
    )
    from google.auth import impersonated_credentials
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    if version("google-ads") != SDK_VERSION:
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
    if output is not None and result.status in ("complete", "empty"):
        retrieved_at = datetime.now(timezone.utc)
        if current(binding.scope) != binding or retrieved_at >= binding.expires:
            raise ValueError("Reporting approval no longer active")
        output.write(json.dumps(_report_data(result, binding, retrieved_at), indent=2, allow_nan=False) + "\n")
    print(json.dumps({"result": result.status, "attempts": result.attempts, "elapsed_ms": round((perf_counter() - start) * 1000, 1)}))
    return 0 if result.status in ("complete", "empty") else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--write-report", action="store_true", help="Save the aggregate to ignored local storage")
    args = parser.parse_args()
    if args.write_report and not args.execute:
        parser.error("--write-report requires --execute")
    logging.disable(logging.CRITICAL)
    try:
        config, binding = _configuration(args.config)
        if not args.execute:
            print("Stage D configuration shape verified offline.")
            return 0
        return _execute(args.config, config, binding, write_report=args.write_report)
    except UnverifiedTimeZone as error:
        print(str(error), file=sys.stderr)
        return 2
    except Exception:
        print("Stage D stopped at a local or credential precondition.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
