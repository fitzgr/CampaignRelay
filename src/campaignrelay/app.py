"""HTTP interface; all identities are fixed fixture identities."""
from __future__ import annotations

from datetime import date
import os
from typing import Any
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from campaignrelay.workflow import DateWindow, build_report, validate_report_access

app = FastAPI(title="CampaignRelay", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "synthetic_fixture"}


@app.get("/api/workspaces/{workspace}/report")
def workspace_report(workspace: str, environment: str = "synthetic", property_ref: str | None = None,
                      search_property: str | None = None,
                      start: date = Query(default=date(2026, 11, 1)), end: date = Query(default=date(2026, 11, 28))) -> dict[str, Any]:
    try:
        return build_report(workspace, environment=environment, property_ref=property_ref, search_property=search_property, window=DateWindow(start=start, end=end))
    except KeyError as exc:
        raise HTTPException(404, "workspace not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/workspaces/{workspace}/reports/{report_id}")
def report_by_id(workspace: str, report_id: str) -> dict[str, Any]:
    if not validate_report_access(report_id, workspace):
        raise HTTPException(404, "report not found")
    return build_report(workspace)


@app.get("/", response_class=HTMLResponse)
def index(workspace: str = "") -> str:
    workspace = workspace or os.environ.get("CAMPAIGNRELAY_DEFAULT_WORKSPACE", "brushbeats")
    try:
        report = build_report(workspace)
    except KeyError as exc:
        raise HTTPException(404, "workspace not found") from exc
    ga, ads, organic = report["ga4"], report["ads"], report["search_console"]
    status = f"GA4 {ga['state']} · Ads {ads['state']} · Search Console {organic['state']}"
    pages = "".join(f"<tr><td>{row['page']}</td><td>{row['device']}</td><td>{row['clicks']}</td><td>{row['matching_ga4_sessions']}</td></tr>" for row in organic["pages"])
    findings = "".join(f"<li><b>{x['state']}</b>: {x['hypothesis']} Evidence: {x['evidence']} Next: {x['next_check']}</li>" for x in report["findings"])
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>CampaignRelay</title><style>body{{font:16px system-ui;max-width:900px;margin:3rem auto;padding:0 1rem;color:#17212b}}.badge{{background:#fff0ca;padding:.3rem .6rem}}table{{border-collapse:collapse}}td,th{{padding:.5rem;border-bottom:1px solid #ddd;text-align:left}}</style></head><body><h1>CampaignRelay readiness</h1><p class='badge'>SYNTHETIC FIXTURE · {report['environment']}</p><form><label>Workspace <select name='workspace'><option value='brushbeats' {'selected' if workspace == 'brushbeats' else ''}>BrushBeats pilot</option><option value='unrelated' {'selected' if workspace == 'unrelated' else ''}>Unrelated business</option></select></label> <button>View</button></form><h2>{report['site']}</h2><p>{report['workspace_id']} · {report['window']['start']} to {report['window']['end']} · {status}</p><p>GA4 sessions: {ga['sessions']} · GA4 key events: {ga['outcome_count']} · Ads spend: {ads['spend']['currency']} {ads['spend']['micros']/1_000_000:.2f} · Ads-attributed conversions: {ads['attributed_conversions']} · Search Console clicks: {organic['total_clicks']}</p><p>Ads cost per observed conversion: {('unavailable' if ads['cost_per_observed_conversion_micros'] is None else f"{ads['currency']} {ads['cost_per_observed_conversion_micros']/1_000_000:.2f}")} · Planning limit: {('not configured' if ads['pacing']['planning_limit_micros'] is None else f"{ads['currency']} {ads['pacing']['planning_limit_micros']/1_000_000:.2f}")}</p><p>GA4 freshness {ga['freshness_hours']} hours / {'complete' if ga['complete'] else 'incomplete'}; Ads freshness {ads.get('freshness_hours','unavailable')} hours / {'complete' if ads['complete'] else 'incomplete'}; Search Console freshness {organic.get('freshness_hours','unavailable')} hours / {'complete' if organic.get('complete',False) else 'incomplete or unconnected'}. Query coverage: {organic.get('query_coverage','unavailable')}.</p><h2>Organic observations and sessions</h2><table><tr><th>Landing page</th><th>Device</th><th>Organic clicks</th><th>GA4 sessions</th></tr>{pages or '<tr><td colspan=4>Unconnected</td></tr>'}</table><h2>Event evidence</h2><ul>{''.join(f"<li>{x['event']}: declared={x['source_declared']}, observed={x['observed']}, GA4 key event={x['ga4_key_event']}, enabled Ads conversion={x['enabled_ads_conversion']}</li>" for x in ga['event_evidence']) or '<li>No event evidence</li>'}</ul><h2>Findings (hypotheses)</h2><ul>{findings or '<li>No findings</li>'}</ul><p>Report ID: {report['report_id']}</p><p><a href='/api/workspaces/{workspace}/report'>View JSON report</a></p></body></html>"""
