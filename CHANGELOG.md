# Changelog

## 0.1.0 — completed SaaS prototype

- Added the static synthetic SaaS demo at `docs/index.html`, including overview, diagnostics, local campaign planning simulation, integrations, and plans.
- Deployed to GitHub Pages at <https://fitzgr.github.io/CampaignRelay/>; Grant reports successful smoke testing.
- No backend, real AI calls, OAuth, billing, customer persistence, or live provider operations are included in the SaaS prototype.

## Desktop implementation (local development)

- Added tenant-bound fixture connectors and read-only readiness report for synthetic GA4, Google Ads and optional Search Console evidence.
- Added rendered report, JSON API, bounded date range, freshness/completeness states, source-separated outcomes and tenant report-ID checks.
- Added opt-in, read-only BrushBeats Dev GA4 access through the official Data API client, including daily, Realtime, and bounded historical brushing reports.
- Google Ads and Search Console remain fixture-only. CampaignRelay itself is not an MCP server; the separate GA4 MCP connector is a development/reference tool and is not in the runtime.
- Added project architecture, security, status, roadmap, and development instructions.
