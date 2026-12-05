# CampaignRelay

CampaignRelay is a local-first, read-only measurement and decision-support product for small website owners. Version **0.1.0** defaults to fixture data. An explicit opt-in mode can read a bounded GA4 report from BrushBeats Dev; it does not make account changes.

The `develop` branch contains the v0.2 application onboarding prototype. It keeps the v0.1 synthetic dashboard and campaign planner, and adds browser-local app settings for fictional BrushBeats and Sample SaaS. This is demonstration persistence, not a customer database. Provider IDs are configuration labels only; the page makes no live provider calls and never stores credentials or tokens.

## Preview the SaaS prototype

From the repository root in PowerShell, run `python -m http.server 8090 --directory docs`, then open <http://127.0.0.1:8090/>. Application registration, editing, removal, app switching and environment selection are saved in the current browser's localStorage. To reset the demo, clear that site's local storage using browser settings. For a fresh profile, use a private window. Do not enter secrets. The demonstration campaign planner only performs local arithmetic; its approval button does not submit an ad or incur spend.

Run the browser store unit checks with `node --test tests/onboarding.test.cjs`.

## Run locally (PowerShell)

Requires Python 3.11+. From this folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install fastapi==0.115.8 uvicorn==0.34.0 pydantic==2.10.6 google-analytics-data==0.23.3 google-auth==2.63.2 pytest==8.3.4 httpx==0.28.1 ruff==0.9.7 mypy==1.15.0
$env:PYTHONPATH = "$PWD\src"
python -m campaignrelay --workspace brushbeats
```

Open <http://127.0.0.1:8000/> for the rendered report. Use `--workspace unrelated` to view the unrelated business profile, or request `GET /api/workspaces/{workspace}/report`. Synthetic identities are fixed by the test server and are never accepted from request parameters. `GET /health` reports service status. Stop with Ctrl+C.

Run checks (after setting `$env:PYTHONPATH` as above):

```powershell
python -m ruff check .
python -m mypy src
python -m pytest
```

The default report is visibly synthetic. BrushBeats has a CAD $100 planning limit which is not a spending recommendation or authorization. Spend and attributed conversions are fixture observations only. Event mappings are configurable per workspace in `src/campaignrelay/fixtures/workspaces.json`. Brushing events are not provider-verified in fixture mode; the profile is intentionally incomplete.

## Local analytics dashboard (v0.3)

Run the default fixture process and open `http://127.0.0.1:8000/analytics` to see the DEMO DATA state. The readiness report remains at `/`.

For an authorized live test, supply a generated ASCII password of at least 32 characters to the server process as `CAMPAIGNRELAY_LOCAL_ANALYTICS_PASSWORD`. Start live mode using the command below with the existing read-only impersonation target and ADC. Open `/analytics` and enter username `brushbeats` and the local password in the browser prompt.

- Daily, seven-day and thirty-day windows end on the last completed day in Toronto. The fetch timestamp and GA4 processing caveat appear alongside the results.
- Use `CAMPAIGNRELAY_GA4_GOALS` and `CAMPAIGNRELAY_GA4_FUNNEL` for comma-separated GA4 event names. Funnels measure active users in ordered steps through the GA4 v1alpha Data API. Goals count the configured events without changing GA4 key events.
- The dashboard links to read-only connection and Realtime endpoints. A successful connection probe confirms property access. It confirms stream activity only if GA4 returns a row for the bound stream.

## Legacy live GA4 development reports

Live mode is fixed to BrushBeats Dev property `567114852`, stream `BrushBeats Dev Web` (stream ID `16472964422`, Measurement ID `G-GH6EXCTYL4`), and the December 4, 2026 daily report. It preserves the daily `eventName`/`streamName` report and adds a separate GA4 Realtime report for minute 29 through minute 0. Daily HTML and JSON retain every returned row for the verified stream, and separately identify missing brushing/flossing start and completion rows. Realtime requests `eventName`, `streamId`, and `streamName` with `eventCount`, filtered to the verified stream ID and unfiltered by event name; all returned events are listed, with brushing and flossing events highlighted. The page and JSON distinguish an empty stream, missing feature-event rows, and API/authentication failures. They contain no fixture GA4 fallback. Live mode does not show synthetic Ads or Search Console counts.

The adapter uses the official Google Analytics Data API Python client. It reads ADC only as the source credential, impersonates the configured target service account, and grants the impersonated credential only `analytics.readonly` scope, matching the existing GA4 connector pattern.

For a read-only historical brushing report, use `/?activity=brushing&start=YYYY-MM-DD&end=YYYY-MM-DD`; JSON is at `/api/workspaces/brushbeats/brushing-activity?start=YYYY-MM-DD&end=YYYY-MM-DD`. Omitting dates uses the last 30 completed days in Toronto. Historical reports are limited to 90 days and cannot include today.

```powershell
$env:CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT = '<the existing read-only target service account>'
python -m campaignrelay --ga4-mode live --workspace brushbeats
```

Make sure the same ADC source used by the existing connector is available in this PowerShell process. No credential file, token, or account value belongs in the repository. The daily report uses the existing connector's read-only `run_report` for property `567114852`, `start_date="2026-12-04"`, `end_date="2026-12-04"`, `dimensions=["eventName", "streamName"]`, and `metrics=["eventCount"]`. Realtime uses the official client's `run_realtime_report` with the verified numeric stream filter and minute range 29–0. Both reports aggregate counts and cannot identify an individual browser session.

## Readiness and interpretation

The shared readiness workflow combines typed GA4, Ads and optional Search Console interfaces. Fixture connectors provide deterministic account/property evidence, bounded dates, freshness and completeness. The Search Console fixture separates aggregate landing-page/device counts from a partial-coverage query sample. Organic clicks, GA4 sessions and Ads-attributed conversions remain separate measures. GA4 key-event marking and Ads conversion enablement are separate setup facts. Cost per observed Ads conversion is unavailable when the observed count is zero or absent. Findings are hypotheses with cited source facts and a next check.

Sources can be unconnected, stale, incomplete, insufficient or scope-incompatible. Only compatible date windows, normalized landing pages and device categories are compared. The unrelated profile has no Search Console connection. No real customer identifiers, email addresses or credentials are seeded.

## Browser application settings

Open **Applications** and edit an existing app or select **New application**. **Save application** keeps the settings open and shows when the app was last saved in America/Toronto. **Cancel** restores the saved version and confirms before discarding unsaved edits. Older apps keep their saved settings and show no save date until their first save in this version.

Each environment has a **GA4 connection · simulated** panel. Select **Discover demo properties**, choose a fictional property and stream, and select **Test connection**. The demo shows read-only status, the last successful test and a simulated authorization that expires after 24 hours. The development sandbox has an unavailable stream for testing the failure state. Save the application to retain the bindings and test results across reloads. These controls run entirely in the browser with fictional data.

## Build identification and deployment

Generate the local static artifact with `python scripts/build_site.py local` and serve `dist/`. The static artifact offers **Version history**, while FastAPI provides `/history` and `/api/build`. See [DEPLOYMENT.md](DEPLOYMENT.md) for Pages settings and the proposed authenticated Cloud Run configuration.

## Architecture and operations

- [Architecture decision record](docs/architecture.md) records boundaries, source semantics and integration sequence.
- [Decision workflow record](docs/decision-workflow.md) describes a future preview → approval → execution → verification process. No approval or execution endpoint exists in this slice.
- CI runs lint, type checks and tests on Windows and Linux. The same commands are available locally above.
- `.env.example` contains safe fixture defaults only; copy it only as a reference and supply no secret values to source control.
- Logs may contain request paths, workspace slugs, status codes and exception classes. They must not contain credentials or raw provider rows. Fixture rows are synthetic.
- Environments are tenant-bound. Production membership checks, OAuth, encrypted token storage, and row-level policy are explicit future work; the synthetic test identity is excluded from production startup.
- The dev-only GA4 adapter is opt-in and pinned to the development property. Google Ads remains fixture-only. Do not run provider calls until the operator explicitly authorizes them.

## Roadmap

Finish this fixture slice first. Next validate authorized read-only GA4 and Ads access, then add read-only Search Console Search Analytics API access with verified property binding, freshness, partial-coverage handling and the same comparison rules. Later: read published GTM configuration; record browser request observation separately from provider receipt; use constrained Tag Assistant/Chrome DevTools only during development; start page diagnostics with PageSpeed Insights Lighthouse and CrUX field data. Geography, device and search intent are initial audience indicators; sparse/withheld demographics remain insufficient; Keyword Planner is authorized market research and Trends alpha exploratory. Merchant Center, Business Profile, BigQuery, Sheets, YouTube Analytics and Firebase remain optional. Community Search Console MCP and Chrome DevTools MCP stay outside runtime.

## License

CampaignRelay is licensed under [PolyForm Noncommercial 1.0.0](LICENSE). No code was copied from the reference GA4 connector.
