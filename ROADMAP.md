# Roadmap

CampaignRelay helps website and application owners find paid and organic growth opportunities, evaluate strategies before spending, and use evidence to improve their decisions. It serves independent developers, entrepreneurs, SaaS businesses, online retailers, local services and other website owners.

**You built something great. Now help people discover it.**

Discover. Simulate. Measure. Grow.

## v0.1.0 — completed

- Static, dependency-free SaaS prototype at `docs/index.html`.
- Synthetic overview, diagnostics, campaign-planning simulation, integration and plan screens.
- Public GitHub Pages deployment at <https://fitzgr.github.io/CampaignRelay/>, reported deployed and smoke-tested by Grant.
- No backend, real AI calls, OAuth, billing, customer persistence, or live ad operations.

## v0.2 — application onboarding (approved for release)

- Add, edit, remove and switch between application workspaces in the prototype.
- Keep production and development website/provider identifiers separate.
- Persist sanitized demo settings in browser localStorage only; no secrets or customer telemetry.
- Seed BrushBeats and a generic SaaS workspace; retain synthetic v0.1 reporting and campaign simulation.
- Document provider interface seams and hosting trade-offs without provisioning.
- Preserve the desktop fixture workflow and opt-in read-only BrushBeats Dev GA4 adapter.

The onboarding review fixes have local automated and Chrome interaction coverage. The separate development preview is hosted at <https://campaignrelay-dev.pages.dev/>. Grant approved v0.2 promotion after initial testing. v0.2 remains a synthetic prototype.

## v0.3 — secure read-only analytics

- Local development supports authenticated BrushBeats Dev reads, reporting windows, goal counts, ordered funnels and Realtime diagnostics. Fixture mode remains the default.
- The authorized BrushBeats Dev smoke test passed for the connection, standard reports, ordered funnel and Realtime. See [STATUS.md](STATUS.md) for the verified revision.
- Validate hosted controls with mocked identity and GA4 before serving live analytics. See the hosting plan in [ARCHITECTURE.md](ARCHITECTURE.md).

## v0.4 — build transparency and hosted pilot preparation

- Record the exact builds on the development site and continue maintaining the approved production release ledger.
- After approval, verify the synthetic Cloud Run pilot with an invited identity before any hosted GA4 read. [Deployment proposal](DEPLOYMENT.md)

## v0.5 — onboarding, simulated GA4 and hosted-pilot preparation

- Preserve app settings after saves and prompt before losing a dirty draft. Simulated GA4 supports independent development and production bindings and status.
- The PowerShell Cloud Run runbook is ready for review. Cloud project, billing and deployment remain pending approval. [Deployment runbook](DEPLOYMENT.md)

- Design shared, environment-bound account connections and app-specific campaign mappings. Keep private account IDs out of the public repository and browser storage.
- Preserve local simulation. Google Ads account discovery, provider access and spending require separate approval. [Architecture](ARCHITECTURE.md)

## v0.6 — secure hosted development pilot (in development)

- Review the Cloud Run runbook, validate current prerequisites and costs, and prepare the private authenticated fixture deployment. Obtain explicit approval for project, billing, region and invitee before provisioning.
- Verify real IAP access, rejection of anonymous and uninvited identities, revocation, tenant/environment isolation, immutable builds, logging and rollback on the deployed fixture revision.
- Enable hosted read-only BrushBeats DEV GA4 only after separate approval and successful security validation. Keep public Pages deployments synthetic. [Stage E implementation plan](STAGE-E.md)

## v0.7 — Growth Intelligence

- Stage A builds an extensible analytics health engine for freshness, event coverage, conversion readiness and evidence-backed delay detection.
- Stage B compares adjacent completed periods and analyzes engagement, ordered funnels and authorized feature and audience aggregates.
- Stage C ships deterministic evidence-backed recommendations. An optional explanation provider is a future, approval-gated extension.
- Stage D starts with measurement readiness and an experiment checklist. Keyword themes, messaging hypotheses and hypothetical budget scenarios are follow-ups.
- Stage E adds a same-origin Growth Intelligence dashboard and a synthetic public preview. Hosted rollout requires approval of the exact scanned image.

v0.7 passed hosted acceptance and serves the private, single-user DEV pilot. The approved v0.6 live and fixture revisions remain available for rollback. The BrushBeats reminder and historical processing investigations are independent. [v0.7 acceptance](V0.7.md#sustained-rollout-gate)

## v0.8 — Advertising Intelligence

- Stage C passed its approved bounded test advertiser read. [Acceptance and revocation](STAGE-C.md#revocation-and-completion) · [Stage D real-account proposal](STAGE-D.md)
- A2–A4 add editable marketing profiles, application-neutral discovery, modeled conversion value, and the guided advisor in the synthetic workspace. The shared intelligence contract is ready for fixture use. Hosted MCP and model adapters remain follow-up work.

- Stages A and B implement per-application editable simulations and fixture-backed read-only reports, with explicit app-to-campaign mappings and independent DEV/PROD bindings.
- Gate Google Ads test-account and authorized real-account reads separately. Keep public builds synthetic and retain the private v0.7 pilot as the hosted baseline. [v0.8 development plan](V0.8.md)

## v0.9 — Organic Growth Intelligence

- The first fixture slice is available on develop, with search reports, mobile/desktop health diagnostics and evidence-backed zero-spend actions.

- Add read-only Google Search Console, PageSpeed Insights and Lighthouse evidence with actionable SEO, accessibility and website health recommendations. Use fixtures to demonstrate organic opportunities that require zero ad spend.
- Gate Search Console access by exact property and URL. Restrict audits to approved public URLs, separate field and lab evidence, and review data handling, quotas and rollback before any private deployment. [Implementation plan](V0.9.md)

### AI Discoverability & Agent Readiness

- The approved DEV and PROD baselines are complete. The private advisor can stage and ingest versioned DEV evidence after separate approval. An owner-only comparator supports DEV/PROD review and independently approved regression captures. [Private workflow](V0.9.md#private-import-and-offline-comparison)

- Phase 1 is implemented on `develop` with a dedicated fixture interface, independent DEV and PROD policies, before-and-after regressions, and a scoped seventh Growth Advisor evidence source. The bounded BrushBeats pilot requires separate execution approval before any live read. [Phase 1 and pilot plan](V0.9.md#ai-discoverability--agent-readiness)

- Extend Organic Growth Intelligence and the Growth Advisor with a dedicated, read-only assessment of AI search discoverability and agent readiness. Keep traditional SEO, AI search, training crawler preferences and agent access distinct.
- MVP: inspect effective `robots.txt` (including CDN-managed directives), sitemap discovery and validity, `llms.txt` availability and content quality, and ARD discovery at `/.well-known/ard.json` or via `rel="ard"`. Check HTTP status, content type, redirects, JSON/schema validity and accidental SPA HTML fallbacks. Treat optional resources that are genuinely absent or not applicable separately from failures; do not require or invent agent capabilities.
- Import versioned Lighthouse/PageSpeed Agentic Browsing findings when available; report unsupported or missing audits as unavailable. Explore WebMCP, MCP/A2A and agent-skill discovery checks as applicable, without invoking advertised tools or exposing private resources.
- Compare independently scoped DEV/PROD results against intended crawl policies (a deliberately blocked DEV site is not a production SEO failure). Provide evidence-linked findings, prioritized zero-ad-spend actions, copyable developer prompts and before/after verification; feed the same evidence contract into the Growth Advisor.
- Begin with fixtures, including valid, missing, malformed and HTML-fallback ARD responses and CDN robots overrides. Use BrushBeats as the proposed first pilot after exact public URL approval. Require bounded read-only requests, destination/redirect validation, isolated workers, retention and quota controls, and explicit approval before provider access or private deployment. No automatic site edits or policy changes.
- Track evolving specifications and use the audits present in each report. Discoverability checks provide no search-ranking or AI citation forecast. [Lighthouse audit configuration](https://github.com/GoogleChrome/lighthouse/blob/v13.6.0/core/config/agentic-browsing-config.js)

## v0.10 — Market and Keyword Intelligence

- First synthetic slice implemented and locally validated. It supports scoped keyword discovery for four example profiles, limited English fixtures for Canada and Halifax, evidence-linked suggestions in Growth Advisor, and handoff to the separate Campaign Planner simulator. All 46 JavaScript and 191 Python tests, Ruff, mypy and local static and pilot artifact builds passed. [Handoff](HANDOFF.md#v010-synthetic-keyword-discovery)
- Review whether to expand fixture geography and language coverage and whether research should persist beyond the current page session.
- The offline slice defines and validates v1 contracts for historical Keyword Planner metrics, provider forecasts, relative Trends series and CampaignRelay simulation assumptions. It checks exact scope and targeting, provenance, period, currency and coverage. Coordinator review and publication are pending. CI run 48800751781 and the public synthetic DEV header and metadata verified the preceding revision `3c900347893e82173ecae57bca749c2d83ebb740`. [Contract semantics](PROVIDERS.md#v010-offline-market-contracts)
- Review official response specifications and field mappings. Confirm Keyword Planner entitlement independently of the Stage C Ads project and verify quotas and charges before an approved trial. Keep Trends fixture-only until approved access and terms support the application. Deploy only after scoped acceptance and rollback review.

## v0.10A - Live Production Analytics (accelerated priority)

Grant approved preparation and implementation on December 11, 2026, ahead of live market provider integration. Reuse the existing authenticated Cloud Run pilot and existing cost controls; no new spending or infrastructure is authorized.

- A1: Implement and test a disabled-by-default, read-only production GA4 binding alongside the independently authorized development binding. Resolve tenant, application and environment server-side before credential resolution; use separate least-privilege identities and property/stream allowlists. Keep public Pages builds synthetic. Never fall back silently from live to fixture data or cross environments.
- A2: Prepare an exact, bounded private production connectivity and reporting trial (realtime, historical totals and event coverage), with separate approval before production GA4 access or permission changes, explicit query limits, reporting time zone, freshness, missing-row versus zero semantics, redaction, retention and revocation. No live trial until approved.
- A3: Prepare an authenticated DEV/PROD analytics dashboard with explicit source and coverage labels, event counts for brushing, flossing, video/music and reminders where present, and clearly qualified funnels and acquisition metrics. Test with synthetic/mocked evidence first. No unsupported conversion or retention claims.
- A4: Prepare exact private hosted revision, security acceptance, cost review and rollback plan; require separate approval before private deployment and any production property read. Verify the existing public synthetic preview remains isolated.

Keyword Planner and Trends live entitlement review remains on the roadmap but follows this accelerated analytics preparation. No production GA4 access, live requests, permission changes, private deployment or additional spending has been approved.

## v0.11 — Conversational Marketing Advisor

- Start with the rule-based Growth Advisor. The development build consolidates seven synthetic evidence sources, source-specific reporting windows, coverage, advertising readiness and developer prompts.
- The private evidence intake and assessment are implemented offline. Previously authorized local reports still require an explicit import approval tied to tenant, application, development environment, provenance and retention. [Private ingestion workflow](ARCHITECTURE.md#private-growth-advisor-evidence-ingestion)
- Grant accepted the offline BrushBeats Development assessment with one validated historical Ads aggregate and four lab artifacts under 30-day private retention. CrUX coverage still requires verified receipts. [Acceptance results](STATUS.md#2026-12-10-private-growth-advisor-acceptance)
- Add genuine natural-language interaction and CampaignRelay's authenticated MCP server. An optional language-model adapter can interpret questions and summarize results from the same scoped intelligence logic as the web UI.
- Approve model data use, credentials, spending, retention and consent before enabling an external model. Verify token audience, tenant isolation, tool authorization, prompt-injection resistance, redaction and rollback before hosted access.

## v0.12 — Specialized Business Intelligence

- Add Google Merchant Center for retailers, and Google Business Profile and Google Maps for local businesses.
- Verify account and location ownership, read permissions, API access and product-specific terms. Review Maps billing, attribution and caching restrictions separately. Gate deployment on mock isolation tests, one authorized bounded read per integration, and revocation and rollback checks.

## v0.13 — Commercial Platform

- Add secure customer accounts, tenant persistence, subscription management and server-side entitlement enforcement.
- Require tenant migration and deletion tests, backup restoration, redacted audit, consent and support procedures. Test payment flows with sandbox credentials. Activate billing only with separate approval after replay, webhook and entitlement tests.

## v1.0 — Commercial SaaS launch

- Require release acceptance for security, privacy, accessibility, resilience, incident response, support and cost controls. Approve the production revision, rollback target, data migrations and public release separately.

## Hosted pilot follow-up

- Define authentication, tenant isolation, server-side secret/OAuth lifecycle, data retention/deletion, audit, and privacy requirements.
- Validate the application data model and onboarding flow with developers before selecting backend hosting.
- Build a server-side provider registry with simulated default and tenant/environment-bound read-only connectors.
- Add secure tenant persistence and migration/export paths before replacing browser-local settings.
- Specify observability, incident response, backups, and cost limits before a hosted pilot.
- Keep Ads mutations and Stripe checkout disabled until separately approved safety and billing designs exist.
- Every integration starts with fixtures and negative authorization tests. Approve API enablement, the first bounded DEV operation, and private deployment as separate steps. Record exact build, security assessment, usage limits and a tested rollback before any promotion. Public previews remain synthetic. The private v0.7 pilot, rollback revisions, both C$7.10 safeguards and January 4, 2027 vulnerability reassessment deadline remain in force. [Provider capability registry](PROVIDERS.md)

## Out of scope until explicit authorization

- Live advertising spend, billing activation, or provider configuration writes.
- Merging `develop` into `main`.

## Hosted analytics dashboard styling

Plan this as a separate UI change after documenting security acceptance for the current fixture image. The hosted dashboard currently uses browser-default typography, inline text links for reporting windows and ungrouped sections. Use the synthetic workspace's navy masthead, teal controls, muted background, white cards, responsive content width and visible focus states. Keep the separate frontend and backend build identifiers, pilot navigation and application environment visible.

Use a summary section for connection state and freshness, accessible Daily, 7 days and 30 days controls, and responsive metric cards and tables for supported data. Keep fixture, disconnected, zero and missing event states legible. Serve any shared styling from the same origin under the existing content policy. Preserve server rendering, authorization and API behavior. Verify keyboard navigation, contrast and narrow-screen layouts with fixtures before proposing a new image for review.
