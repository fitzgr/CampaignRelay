# CampaignRelay

CampaignRelay is a local-first, read-only measurement and decision-support product for small website owners. Version **0.1.0** is a fixture-backed vertical slice. It does not connect to Google or make account changes.

## Run locally (PowerShell)

Requires Python 3.11+. From this folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install fastapi==0.115.8 uvicorn==0.34.0 pydantic==2.10.6 pytest==8.3.4 httpx==0.28.1 ruff==0.9.7 mypy==1.15.0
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

The report is visibly synthetic. BrushBeats has a CAD $100 planning limit which is not a spending recommendation or authorization. Spend and attributed conversions are fixture observations only. Event mappings are configurable per workspace in `src/campaignrelay/fixtures/workspaces.json`. Brushing events are not provider-verified; the profile is intentionally incomplete.

## Readiness and interpretation

The shared readiness workflow combines typed GA4, Ads and optional Search Console interfaces. Fixture connectors provide deterministic account/property evidence, bounded dates, freshness and completeness. The Search Console fixture separates aggregate landing-page/device counts from a partial-coverage query sample. Organic clicks, GA4 sessions and Ads-attributed conversions remain separate measures. GA4 key-event marking and Ads conversion enablement are separate setup facts. Cost per observed Ads conversion is unavailable when the observed count is zero or absent. Findings are hypotheses with cited source facts and a next check.

Sources can be unconnected, stale, incomplete, insufficient or scope-incompatible. Only compatible date windows, normalized landing pages and device categories are compared. The unrelated profile has no Search Console connection. No real customer identifiers, email addresses or credentials are seeded.

## Architecture and operations

- [Architecture decision record](docs/architecture.md) records boundaries, source semantics and integration sequence.
- [Decision workflow record](docs/decision-workflow.md) describes a future preview → approval → execution → verification process. No approval or execution endpoint exists in this slice.
- CI runs lint, type checks and tests on Windows and Linux. The same commands are available locally above.
- Logs may contain request paths, workspace slugs, status codes and exception classes. They must not contain credentials or raw provider rows. Fixture rows are synthetic.
- Environments are tenant-bound. Production membership checks, OAuth, encrypted token storage, and row-level policy are explicit future work; the synthetic test identity is excluded from production startup.
- Next dev-only milestone: authorize a dedicated development account/property, then validate read-only GA4 and Ads access without production credentials. Do not run provider calls until the operator explicitly authorizes them.

## Roadmap

Finish this fixture slice first. Next validate authorized read-only GA4 and Ads access, then add read-only Search Console Search Analytics API access with verified property binding, freshness, partial-coverage handling and the same comparison rules. Later: read published GTM configuration; record browser request observation separately from provider receipt; use constrained Tag Assistant/Chrome DevTools only during development; start page diagnostics with PageSpeed Insights Lighthouse and CrUX field data. Geography, device and search intent are initial audience indicators; sparse/withheld demographics remain insufficient; Keyword Planner is authorized market research and Trends alpha exploratory. Merchant Center, Business Profile, BigQuery, Sheets, YouTube Analytics and Firebase remain optional. Community Search Console MCP and Chrome DevTools MCP stay outside runtime.

## License

CampaignRelay is licensed under [PolyForm Noncommercial 1.0.0](LICENSE). No code was copied from the reference GA4 connector.
