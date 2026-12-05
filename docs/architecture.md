# Architecture decision record

## Status

Accepted for provisional 0.1.0 (2026-12-04).

## Decision

Use one Python 3.11+ FastAPI service with server-known synthetic identities, fixture connectors and a rendered HTML/JSON report. Keep provider access behind typed GA4, Ads and Search Console interfaces. Queries are bounded to a selected tenant-bound property/account and at most 90 days. Store currency amounts as integer micros with ISO currency. Keep GA4 outcomes, Search Console clicks, website sessions and Ads-attributed conversions distinct. Report provider-declared event, observed event, GA4 key-event marking, Ads goal and enabled Ads conversion as separate facts. Missing or incompatible facts are explicit states.

BrushBeats and the unrelated profile are synthetic examples. No customer IDs, credentials, or application code are included. Search Console query rows are a partial-coverage sample; aggregate rows are separate. Event mappings are workspace configurable. Diagnoses are hypotheses with evidence and a next check.

## Boundaries and operations

The synthetic server accepts only fixture workspace slugs; production mode must not import or expose test identity. Production membership authorization, tenant-bound provider references, OAuth consent, encrypted token storage, and row-level data policy must be implemented before production provider access. Logs may include route, workspace slug, response status and exception class; do not log auth material or raw provider payloads.

An opt-in live GA4 dev report is separately bound to BrushBeats Dev property `567114852`, verified web stream `BrushBeats Dev Web` (`16472964422`), and date `2026-12-04`. It preserves the daily report and adds a separate Realtime report for minute 29 through 0, filtered by stream ID but not by event. The HTML and JSON expose every returned event and emphasize brushing/flossing event rows, while distinguishing a stream with no rows, absent feature-event rows, and API failures. It uses the official Data API Python client with ADC source credentials impersonating the configured read-only service account at `analytics.readonly` scope. It never falls back to fixture GA4 data after auth/API failure. Google Ads and Search Console remain fixture-only.

CI runs Ruff, mypy and pytest on Windows and Linux. Local PowerShell commands are in README. Inspect the local report with `python -m campaignrelay --workspace brushbeats`, then open localhost:8000; JSON is available at `/api/workspaces/brushbeats/report`. Current state, counts, freshness and completeness are synthetic fixture data.

## Integration sequence

1. Complete and verify the fixture slice (this milestone).
2. In a dedicated dev-only environment, validate authorized read-only GA4 and Ads access. No provider calls without explicit operator approval.
3. Add official Search Console Search Analytics API as the first new provider, using read-only scope, verified property binding to tenant and approved site, bounded dates, freshness and partial-coverage semantics. Use same comparisons as fixtures. Community Search Console MCP and Chrome DevTools MCP remain development references outside runtime.
4. Add diagnostics: read published GTM config where present; record browser request observation separately from provider receipt; use Tag Assistant/Chrome DevTools for authorized public-site development checks with constrained browser actions in production. Start landing page diagnostics with PageSpeed Insights Lighthouse; use dedicated CrUX API for field evidence.
5. Start audience indicators with geography, device and search intent. Mark withheld/sparse GA4 demographics insufficient. Treat Keyword Planner as authorized market research and Trends alpha as exploratory. Merchant Center, Business Profile, BigQuery, Sheets, YouTube Analytics and Firebase are optional roadmap items.
