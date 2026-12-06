"""Local HTTP interface for fixture and authenticated development analytics."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta, timezone
from html import escape
import os
from typing import Any
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from campaignrelay import __version__, pilot
from campaignrelay.build_info import DEMO_SCRIPTS, SHA, runtime_build
from campaignrelay.build_ui import (
    artifact_directory, content_policy, frontend_build, hosted_frontend, page_header, pilot_runtime,
    status_label, unavailable_page, version_history,
)

from campaignrelay.analytics import analytics_mode as _mode, authenticated, router as analytics_router
from campaignrelay.growth_routes import router as growth_router

from campaignrelay.workflow import DateWindow, validate_report_access
from campaignrelay.providers import select_analytics_provider
from campaignrelay.live_ga4 import (
    DEV_PROPERTY_ID, REPORT_DATE, LiveGA4Error, _toronto_time, build_brushing_activity_report,
    validate_hosted_credentials_config,
)

app = FastAPI(title="CampaignRelay", version=__version__, docs_url=None, redoc_url=None)
app.include_router(analytics_router)
app.include_router(growth_router)


pilot_limit = pilot.PilotLimit()
PUBLIC_ENDPOINTS = frozenset({"/health", "/ready", "/api/build"})


def _pilot_configuration() -> pilot.PilotConfig:
    config = pilot.PilotConfig.load()
    if _mode() == "live":
        identity = runtime_build()
        if (
            identity["environment"] != "DEV" or identity["branch"] != "develop"
            or not SHA.fullmatch(identity["commit"])
            or os.getenv("CAMPAIGNRELAY_PILOT_LIVE") != "enabled"
            or not os.getenv("CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT", "").strip()
        ):
            raise ValueError("Hosted live analytics is disabled")
        try:
            validate_hosted_credentials_config()
        except LiveGA4Error:
            raise ValueError("Hosted live analytics is misconfigured") from None
    return config


def _pilot_response(request: Request, status: int, message: str) -> Response:
    accept_html = "text/html" in request.headers.get("accept", "")
    if not request.url.path.startswith("/api/") and accept_html:
        return HTMLResponse(unavailable_page(message), status_code=status)
    return JSONResponse({"detail": message}, status_code=status)


async def _pilot_request(
    request: Request, call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    try:
        config = _pilot_configuration()
    except (ValueError, HTTPException):
        return _pilot_response(request, 503, "Pilot unavailable")
    if request.method not in {"GET", "HEAD"} or len(request.scope["query_string"]) > 1024:
        return _pilot_response(request, 400, "Unsupported request")
    cross_site = request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}
    top_level_page = (
        request.url.path in pilot.PAGES
        and request.headers.get("sec-fetch-mode") == "navigate"
        and request.headers.get("sec-fetch-dest") == "document"
    )
    if cross_site and not top_level_page:
        pilot.AUDIT.warning("pilot_access decision=denied reason=cross_site")
        return _pilot_response(request, 403, "Same-origin access required")
    assertions = request.headers.getlist("x-goog-iap-jwt-assertion")
    if len(assertions) != 1 or not await run_in_threadpool(pilot.permitted, assertions[0], config):
        pilot.AUDIT.warning("pilot_access decision=denied reason=identity")
        return _pilot_response(request, 401, "Pilot authentication required")
    denial = pilot.route_denial(request.url.path)
    if denial is not None:
        pilot.AUDIT.warning("pilot_access decision=denied reason=%s", denial)
        return _pilot_response(request, 403, "Application scope denied")
    try:
        if request.url.path in {"/analytics", "/growth"} or request.url.path.startswith("/api/analytics/"):
            if not pilot_limit.acquire():
                pilot.AUDIT.warning("pilot_access decision=denied reason=rate_limit")
                return _pilot_response(request, 429, "Retry later")
            try:
                response = await call_next(request)
            finally:
                pilot_limit.release()
        else:
            response = await call_next(request)
        pilot.AUDIT.info("pilot_access decision=admitted tenant=brushbeats status=%s",
                         response.status_code)
        return response
    except Exception:
        pilot.AUDIT.warning("pilot_access decision=failed reason=internal")
        return _pilot_response(request, 503, "Pilot unavailable")


@app.middleware("http")
async def protect_live_reports(
    request: Request, call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    if request.url.path in PUBLIC_ENDPOINTS:
        return await call_next(request)
    runtime = os.getenv("CAMPAIGNRELAY_RUNTIME", "local")
    if runtime == "pilot":
        response = await _pilot_request(request, call_next)
        response.headers.setdefault("Content-Security-Policy", content_policy())
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
        })
        return response
    if runtime != "local" or os.getenv("K_SERVICE"):
        return JSONResponse({"detail": "Invalid runtime configuration"}, status_code=503)
    try:
        mode = _mode()
    except HTTPException as exc:
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    if mode == "fixture":
        return await call_next(request)
    if not authenticated(request.headers.get("Authorization", "")):
        response = _pilot_response(request, 401, "Local analytics authentication required")
        response.headers["WWW-Authenticate"] = 'Basic realm="CampaignRelay local analytics"'
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health() -> dict[str, str]:
    mode = _mode()
    return {"status": "ok", "mode": "live_ga4_dev" if mode == "live" else "synthetic_fixture"}


@app.get("/ready")
def readiness() -> Response:
    try:
        _mode()
        if pilot_runtime():
            _pilot_configuration()
            required = ("index.html", "history.html", "history.json", "build.json", *DEMO_SCRIPTS)
            if not all((artifact_directory() / file).is_file() for file in required):
                raise ValueError("Pilot assets missing")
            if not all(SHA.fullmatch(info["commit"]) for info in (frontend_build(), runtime_build())):
                raise ValueError("Pilot build not verified")
        elif os.getenv("CAMPAIGNRELAY_RUNTIME", "local") != "local" or os.getenv("K_SERVICE"):
            raise ValueError("Invalid runtime")
    except (ValueError, HTTPException):
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ready"})


@app.get("/api/build")
def build_metadata() -> dict[str, Any]:
    return {"frontend": frontend_build(), "backend": runtime_build()}


@app.get("/history", response_class=HTMLResponse)
def versions() -> str:
    state = "DEMO DATA" if _mode() == "fixture" else "DISCONNECTED"
    return version_history(state)


@app.get("/demo/", include_in_schema=False)
@app.get("/demo/{asset}", include_in_schema=False)
def demo(asset: str = "index.html") -> Response:
    files = {"index.html": "text/html", "history.html": "text/html", "growth.html": "text/html",
             "build.json": "application/json", **dict.fromkeys(DEMO_SCRIPTS, "text/javascript")}
    if not pilot_runtime() or asset not in files:
        raise HTTPException(404)
    file = artifact_directory() / asset
    if not file.is_file():
        raise HTTPException(503, "Pilot assets unavailable")
    if files[asset] == "text/html":
        html = hosted_frontend(file.read_text(encoding="utf-8"))
        return HTMLResponse(html, headers={"Content-Security-Policy": content_policy(html)})
    return FileResponse(file, media_type=files[asset])


def _local_documentation(response: HTMLResponse) -> HTMLResponse:
    state = "DEMO DATA" if _mode() == "fixture" else "DISCONNECTED"
    html = bytes(response.body).decode("utf-8")
    return HTMLResponse(html.replace("<body>", "<body>" + page_header(state), 1))


@app.get("/docs", include_in_schema=False)
def api_docs() -> HTMLResponse:
    return _local_documentation(get_swagger_ui_html(
        openapi_url="/openapi.json", title="CampaignRelay API",
        oauth2_redirect_url="/docs/oauth2-redirect",
    ))


@app.get("/docs/oauth2-redirect", include_in_schema=False)
def oauth_redirect() -> HTMLResponse:
    return _local_documentation(get_swagger_ui_oauth2_redirect_html())


@app.get("/redoc", include_in_schema=False)
def api_reference() -> HTMLResponse:
    return _local_documentation(get_redoc_html(
        openapi_url="/openapi.json", title="CampaignRelay API reference",
    ))


def _report(workspace: str, *, environment: str | None = None,
            property_ref: str | None = None, search_property: str | None = None,
            start: date | None = None, end: date | None = None) -> dict[str, Any]:
    if _mode() == "live":
        if environment not in (None, "development"):
            raise ValueError("Live GA4 is restricted to the development environment")
        if search_property is not None:
            raise ValueError("Search Console selection is not available in live GA4 mode")
        if start not in (None, REPORT_DATE) or end not in (None, REPORT_DATE):
            raise ValueError("Live GA4 is restricted to 2026-12-04")
        period = DateWindow(start=REPORT_DATE, end=REPORT_DATE)
        return select_analytics_provider("live").report(
            _ProviderRequest(workspace, environment, property_ref, search_property, period),
        )
    period = DateWindow(start=start or date(2026, 11, 1), end=end or date(2026, 11, 28))
    return select_analytics_provider("fixture").report(
        _ProviderRequest(workspace, environment, property_ref, search_property, period),
    )


class _ProviderRequest:
    def __init__(self, workspace: str, environment: str | None, property_ref: str | None,
                 search_property: str | None, window: DateWindow) -> None:
        self.workspace = workspace
        self.environment = environment
        self.property_ref = property_ref
        self.search_property = search_property
        self.window = window


@app.get("/api/workspaces/{workspace}/report")
def workspace_report(workspace: str, environment: str | None = None, property_ref: str | None = None,
                      search_property: str | None = None,
                      start: date | None = Query(default=None), end: date | None = Query(default=None)) -> dict[str, Any]:
    try:
        return _report(workspace, environment=environment, property_ref=property_ref,
                        search_property=search_property, start=start, end=end)
    except KeyError as exc:
        raise HTTPException(404, "workspace not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def _last_completed_30_days() -> tuple[date, date]:
    end_date = _toronto_time(datetime.now(timezone.utc)).date() - timedelta(days=1)
    return end_date - timedelta(days=29), end_date


@app.get("/api/workspaces/{workspace}/brushing-activity")
def brushing_activity_report(workspace: str, start: date | None = None,
                             end: date | None = None) -> dict[str, Any]:
    if _mode() != "live":
        raise HTTPException(422, "Brushing activity requires live GA4 development mode")
    default_start, default_end = _last_completed_30_days()
    try:
        return build_brushing_activity_report(
            workspace=workspace, start_date=start or default_start, end_date=end or default_end,
        )
    except KeyError as exc:
        raise HTTPException(404, "workspace not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/workspaces/{workspace}/reports/{report_id}")
def report_by_id(workspace: str, report_id: str) -> dict[str, Any]:
    if _mode() == "live":
        if workspace != "brushbeats" or report_id != "live-brushbeats-dev-2026-12-04":
            raise HTTPException(404, "report not found")
        return _report(workspace, environment="development", property_ref=DEV_PROPERTY_ID)
    if not validate_report_access(report_id, workspace):
        raise HTTPException(404, "report not found")
    return _report(workspace)


def _render_live(report: dict[str, Any]) -> str:
    ga = report["ga4"]
    realtime = report["realtime"]
    daily_rows = "".join(
        f"<tr><td>{escape(event['event_name'])}</td><td>{event['event_count'] if event['row_returned'] else 'No row returned'}</td></tr>"
        for event in ga.get("events", [])
    )
    tracked_daily_rows = "".join(
        f"<tr><td>{escape(event['event_name'])}</td><td>{event['event_count'] if event['row_returned'] else 'No row returned'}</td></tr>"
        for event in ga.get("tracked_events", [])
    )
    feature_rows = "".join(
        f"<tr><td>{escape(event['event_name'])}</td><td>{event['event_count'] if event['row_returned'] else 'No row returned in this window'}</td></tr>"
        for event in realtime.get("featured_events", [])
    )
    all_rows = "".join(
        f"<tr><td>{escape(event['event_name'])}</td><td>{escape(event['stream_id'])}</td><td>{escape(event['stream_name'])}</td><td>{event['event_count']}</td></tr>"
        for event in realtime.get("events", [])
    )
    daily_error = (f"<p role='alert'>Daily GA4 {escape(ga['state'].replace('_', ' '))}: "
                   f"{escape(ga.get('error_class', 'UnknownError'))}</p>" if ga["state"] != "ready" else "")
    if realtime["state"] in {"api_error", "authentication_error"}:
        realtime_status = (f"<p role='alert'>Realtime API failure ({escape(realtime['state'].replace('_', ' '))}): "
                           f"{escape(realtime.get('error_class', 'UnknownError'))}</p>")
    elif realtime["state"] == "empty_stream":
        realtime_status = "<p>No event rows returned for this stream in the last 30 minutes (empty stream).</p>"
    else:
        realtime_status = "<p>Realtime read succeeded. Missing feature rows below mean that event had no row in this window.</p>"
    header = page_header(status_label(ga["state"]))
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>CampaignRelay · Live GA4</title><style>body{{font:16px system-ui;max-width:900px;margin:3rem auto;padding:0 1rem;color:#17212b}}table{{border-collapse:collapse;margin-bottom:1.5rem}}td,th{{padding:.6rem;border-bottom:1px solid #ddd;text-align:left}}.badge{{background:#def4e7;padding:.3rem .6rem}}.featured{{background:#fff4d2}}</style></head><body>{header}<h1>CampaignRelay · Live GA4</h1><p class='badge'>LIVE GA4 · development only · daily and Realtime counts are separate</p><h2>{escape(ga.get('property_name', 'BrushBeats Dev'))}</h2><p>Property: {escape(ga['property_id'])} · Stream: {escape(ga.get('stream_name', 'BrushBeats Dev Web'))} ({escape(ga.get('stream_id', '16472964422'))}) · Measurement ID: {escape(ga.get('measurement_id', 'G-GH6EXCTYL4'))}</p><p>Site: {escape(report['site'])} · Time zone: America/Toronto</p>{daily_error}<h2>Daily report</h2><p>Reporting date: {escape(ga.get('date_range', {}).get('start', report['window']['start']))} · Fetched at: {escape(ga.get('fetched_at', 'unavailable'))}</p><h3>Brushing and flossing event coverage</h3><table class='featured'><tr><th>Event name</th><th>Daily event count</th></tr>{tracked_daily_rows or '<tr><td colspan=2>No tracked event rows</td></tr>'}</table><h3>All events returned for the selected stream</h3><table><tr><th>Event name</th><th>Daily event count</th></tr>{daily_rows or '<tr><td colspan=2>No event rows returned</td></tr>'}</table><h2>GA4 Realtime · Last 30 minutes</h2><p>Property: {escape(realtime.get('property_name', 'BrushBeats Dev'))} · Stream: {escape(realtime.get('stream_name', 'BrushBeats Dev Web'))} ({escape(realtime.get('stream_id', '16472964422'))}) · Measurement ID: {escape(realtime.get('measurement_id', 'G-GH6EXCTYL4'))}</p><p>Reporting window: minute 29 through minute 0 · Fetched at: {escape(realtime.get('fetched_at', 'unavailable'))} (America/Toronto)</p>{realtime_status}<h3>Brushing and flossing events</h3><table class='featured'><tr><th>Event name</th><th>Realtime event count</th></tr>{feature_rows or '<tr><td colspan=2>No brushing_* or flossing_* event rows</td></tr>'}</table><h3>All events returned for this stream</h3><table><tr><th>Event name</th><th>Stream ID</th><th>Stream name</th><th>Realtime event count</th></tr>{all_rows or '<tr><td colspan=4>No rows returned</td></tr>'}</table><p>Daily and Realtime counts use separate API reports and windows. Rows are aggregated by event and stream; they cannot identify an individual test session.</p><p>Sources: {escape(ga['source'])}; {escape(realtime['source'])}</p></body></html>"""


def _render_brushing_activity(report: dict[str, Any]) -> str:
    ga = report["ga4"]
    events = "".join(
        f"<tr><td>{escape(row['event_name'])}</td><td>{row['event_count']}</td></tr>"
        for row in ga.get("events", [])
    ) or "<tr><td colspan='2'>No brushing_* event rows returned</td></tr>"
    rows = []
    for row in ga.get("daily_rows", []):
        starts = row["starts"]["event_count"] if row["starts"]["row_returned"] else "No row returned"
        completions = row["completions"]["event_count"] if row["completions"]["row_returned"] else "No row returned"
        flag = "No brushing_* rows returned" if row["no_brushing_rows"] else ""
        rows.append(
            f"<tr><td>{escape(row['date'])}</td><td>{starts}</td>"
            f"<td>{completions}</td><td>{flag}</td></tr>"
        )
    status = (f"<p role='alert'>GA4 {escape(ga['state'].replace('_', ' '))}: "
              f"{escape(ga.get('error_class', 'UnknownError'))}</p>" if ga["state"] != "ready" else "")
    start_date = ga.get("date_range", {}).get("start", "unavailable")
    end_date = ga.get("date_range", {}).get("end", "unavailable")
    header = page_header(status_label(ga["state"]))
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>CampaignRelay · Brushing activity</title><style>body{{font:16px system-ui;max-width:1000px;margin:3rem auto;padding:0 1rem;color:#17212b}}table{{border-collapse:collapse;margin-bottom:1.5rem}}td,th{{padding:.5rem;border-bottom:1px solid #ddd;text-align:left}}.badge{{background:#def4e7;padding:.3rem .6rem}}.empty{{background:#fff4d2}}</style></head><body>{header}<h1>CampaignRelay · Live brushing activity</h1><p class='badge'>LIVE GA4 · development only · read-only</p><p>Property: {escape(ga.get('property_name', 'BrushBeats Dev'))} ({escape(ga.get('property_id', '567114852'))}) · Stream: {escape(ga.get('stream_name', 'BrushBeats Dev Web'))} ({escape(ga.get('stream_id', '16472964422'))}) · Measurement ID: {escape(ga.get('measurement_id', 'G-GH6EXCTYL4'))}</p><p>Completed-day range: {escape(start_date)} through {escape(end_date)} · Time zone: America/Toronto · Fetched at: {escape(ga.get('fetched_at', 'unavailable'))}</p><p>Dimensions: date, eventName · Metric: eventCount · Stream filter: streamId = 16472964422</p>{status}<h2>Returned brushing_* event totals</h2><table><tr><th>Event name</th><th>Event count total</th></tr>{events}</table><h2>Daily starts and completions</h2><p>“No row returned” means GA4 returned no row for that event/date; it is distinct from an explicit zero.</p><table><tr><th>Date</th><th>brushing_started</th><th>brushing_completed</th><th>Coverage</th></tr>{''.join(rows) or '<tr><td colspan=4>No daily rows available</td></tr>'}</table><p><a href='/api/workspaces/brushbeats/brushing-activity?start={escape(start_date)}&amp;end={escape(end_date)}'>View JSON report</a></p></body></html>"""


@app.get("/", response_class=HTMLResponse, response_model=None)
def index(workspace: str = "", activity: str = "", start: date | None = None,
          end: date | None = None) -> str | Response:
    workspace = workspace or os.environ.get("CAMPAIGNRELAY_DEFAULT_WORKSPACE", "brushbeats")
    if pilot_runtime():
        return RedirectResponse("/analytics")
    if activity == "brushing":
        if _mode() != "live":
            raise HTTPException(422, "Brushing activity requires live GA4 development mode")
        default_start, default_end = _last_completed_30_days()
        try:
            report = build_brushing_activity_report(
                workspace=workspace, start_date=start or default_start, end_date=end or default_end,
            )
        except KeyError as exc:
            raise HTTPException(404, "workspace not found") from exc
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        return _render_brushing_activity(report)
    try:
        report = _report(workspace, environment="development" if _mode() == "live" else "synthetic")
    except KeyError as exc:
        raise HTTPException(404, "workspace not found") from exc
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    if report.get("mode") == "live_ga4":
        return _render_live(report)
    ga, ads, organic = report["ga4"], report["ads"], report["search_console"]
    status = f"GA4 {ga['state']} · Ads {ads['state']} · Search Console {organic['state']}"
    pages = "".join(f"<tr><td>{row['page']}</td><td>{row['device']}</td><td>{row['clicks']}</td><td>{row['matching_ga4_sessions']}</td></tr>" for row in organic["pages"])
    findings = "".join(f"<li><b>{x['state']}</b>: {x['hypothesis']} Evidence: {x['evidence']} Next: {x['next_check']}</li>" for x in report["findings"])
    header = page_header("DEMO DATA")
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>CampaignRelay</title><style>body{{font:16px system-ui;max-width:900px;margin:3rem auto;padding:0 1rem;color:#17212b}}.badge{{background:#fff0ca;padding:.3rem .6rem}}table{{border-collapse:collapse}}td,th{{padding:.5rem;border-bottom:1px solid #ddd;text-align:left}}</style></head><body>{header}<h1>CampaignRelay readiness</h1><p class='badge'>SYNTHETIC FIXTURE · {report['environment']}</p><form><label>Workspace <select name='workspace'><option value='brushbeats' {'selected' if workspace == 'brushbeats' else ''}>BrushBeats pilot</option><option value='unrelated' {'selected' if workspace == 'unrelated' else ''}>Unrelated business</option></select></label> <button>View</button></form><h2>{report['site']}</h2><p>{report['workspace_id']} · {report['window']['start']} to {report['window']['end']} · {status}</p><p>GA4 sessions: {ga['sessions']} · GA4 key events: {ga['outcome_count']} · Ads spend: {ads['spend']['currency']} {ads['spend']['micros']/1_000_000:.2f} · Ads-attributed conversions: {ads['attributed_conversions']} · Search Console clicks: {organic['total_clicks']}</p><p>Ads cost per observed conversion: {('unavailable' if ads['cost_per_observed_conversion_micros'] is None else f"{ads['currency']} {ads['cost_per_observed_conversion_micros']/1_000_000:.2f}")} · Planning limit: {('not configured' if ads['pacing']['planning_limit_micros'] is None else f"{ads['currency']} {ads['pacing']['planning_limit_micros']/1_000_000:.2f}")}</p><p>GA4 freshness {ga['freshness_hours']} hours / {'complete' if ga['complete'] else 'incomplete'}; Ads freshness {ads.get('freshness_hours','unavailable')} hours / {'complete' if ads['complete'] else 'incomplete'}; Search Console freshness {organic.get('freshness_hours','unavailable')} hours / {'complete' if organic.get('complete',False) else 'incomplete or unconnected'}. Query coverage: {organic.get('query_coverage','unavailable')}.</p><h2>Organic observations and sessions</h2><table><tr><th>Landing page</th><th>Device</th><th>Organic clicks</th><th>GA4 sessions</th></tr>{pages or '<tr><td colspan=4>Unconnected</td></tr>'}</table><h2>Event evidence</h2><ul>{''.join(f"<li>{x['event']}: declared={x['source_declared']}, observed={x['observed']}, GA4 key event={x['ga4_key_event']}, enabled Ads conversion={x['enabled_ads_conversion']}</li>" for x in ga['event_evidence']) or '<li>No event evidence</li>'}</ul><h2>Findings (hypotheses)</h2><ul>{findings or '<li>No findings</li>'}</ul><p>Report ID: {report['report_id']}</p><p><a href='/api/workspaces/{workspace}/report'>View JSON report</a></p></body></html>"""
