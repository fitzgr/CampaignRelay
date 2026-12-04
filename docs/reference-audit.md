# Reference audit

## Existing GA4 connector

Read-only inspection was performed in `E:\$micro\google-analytics-mcp` at both `main` and `develop/v0.2.0`; both refs resolve to source SHA `b2edcc9a5613affacdd344a7be0400d6726fd561`.

Files inspected:

- `src/ga4_mcp/server.py` — bounded property allowlisting and typed Google clients; writes require write allowlist, separate scope, expiring preview, matching local approval, validation, atomic consumption and sanitized audit.
- `tests/test_server.py` — validates approval binding, expiry, field/resource bounds, replay and concurrency.
- `VERIFICATION.md` — records read-only provider validation and development-only writes.
- `LICENSE` and `NOTICE` — Apache-2.0 terms and Google attribution.
- `AGENTS.md` — connector-specific credential and authorization constraints.

CampaignRelay copies no source code from this repository. The approval approach informs only the future workflow design in `decision-workflow.md`; this release has no write endpoint or GA4 config operation.

Google Analytics MCP, Google Ads MCP, Search Console Search Analytics API, community Search Console MCP and Chrome DevTools MCP are recorded as integration references only. No external server is in the application runtime, and no live provider call was made.
