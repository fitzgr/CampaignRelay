# Architecture overview

CampaignRelay currently has two separate implementations that share the repository:

1. **SaaS prototype (`main`, stable releases):** a static HTML application in `docs/index.html`, served by the GitHub Actions Pages workflow from `main`. It uses synthetic sample data and browser-local campaign simulation. It has no backend, authentication, real AI calls, provider connection, checkout, or live advertising operation.
2. **Desktop/local app (`develop`):** a Python FastAPI application in `src/campaignrelay`. The default mode uses synthetic GA4, Google Ads, and optional Search Console fixtures. It provides an HTML report and JSON API. An opt-in live mode calls the official Google Analytics Data API Python client for the authorized BrushBeats Dev property, with an impersonated credential limited to `analytics.readonly`. Live GA4 access is dev-only; Google Ads and Search Console remain fixture-only.
3. **v0.2 onboarding prototype (`develop`):** extends the static UI with application CRUD, application/environment selection, and separate production/development configuration. `docs/onboarding.js` stores only sanitized demonstration settings in browser `localStorage`. It is not a customer database and the public page has no backend or identity layer. Synthetic dashboard and campaign data remain the default.

## Application configuration and provider boundaries

The prototype stores app name, description, app type, website URLs, GA4 property IDs, optional Ads customer IDs, business objective, conversion goal, budget, time zone and currency. Demo defaults intentionally omit real provider IDs. Browser storage must never contain OAuth credentials, API keys, access tokens, or customer analytics data. Production tenant records and authorization must live server-side with authenticated tenant-scoped access, encryption, audit records, and deletion/retention policy.

The desktop `workflow.py` defines GA4, Ads and Search Console connector protocols with fixture implementations. `providers.py` now supplies an application-level analytics provider protocol, a simulated implementation and an explicit live GA4 implementation selector. Fixture mode is the default; live mode delegates to the existing read-only dev adapter in `live_ga4.py`. Planned adapters include MCP tool clients, constrained AI analysis, Stripe entitlement management, and future marketing platforms. None is called by the static UI; Ads mutations, AI provider calls and Stripe payments are not implemented.

Use a preview → approval → execution → verification sequence for future provider actions, with an audit record for each decision. Ads execution and billing remain disabled. Provider interfaces must carry tenant and environment scope explicitly and reject production writes by default.

## Hosting evaluation (no live backend provisioned)

- **GitHub Pages:** keep for the public synthetic prototype. It serves static assets and is not suitable as free hosting for a commercial SaaS or for server-side runtime. See [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits).
- **Cloudflare Workers + Static Assets + D1:** edge delivery and a small operational footprint; D1 and Workers have usage-based limits/pricing, and a secure OAuth/database design still needs to be built. The current Python FastAPI service would need a runtime port or a separate Python backend. Review [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/), [D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/), and [Workers Static Assets](https://developers.cloudflare.com/workers/static-assets/) before a decision.
- **Google Cloud Run:** preserves the Python/FastAPI direction with managed containers and scale-to-zero options. It introduces cloud IAM, project, database, networking and billing configuration. Review [Cloud Run pricing](https://cloud.google.com/run/pricing) and regional costs before provisioning.
- **Render:** straightforward managed Python deployment and lower operational overhead, with paid always-on compute and managed database costs to evaluate. See [Render pricing](https://render.com/pricing).

Initial recommendation: retain Pages for this demo and evaluate Cloud Run against Render for the first authenticated Python backend. Choose only after defining tenant isolation, OAuth token lifecycle, data residency/retention, backup, and monthly cost requirements. No paid resources were provisioned for v0.2.

## Separate static development preview

- Keep the public GitHub Pages release on the `main` workflow's generated `dist` artifact. The public release and `develop` keep their own commit histories. GitHub allows one Pages site per repository, so a GitHub Pages development site would require a separate repository. Its default URL would share the production origin and therefore browser storage. [GitHub Pages site limits and URL format](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)
- Use the dedicated Cloudflare Pages project `campaignrelay-dev` for the synthetic preview. Bind its primary deployment to `develop`, disable other branch previews, and build the static sources in `docs` into `dist`. The project has a stable HTTPS hostname, <https://campaignrelay-dev.pages.dev/>, an independent deployment history and browser storage isolated by origin. The preview retains the v0.2 development label and visible application environment selector. [Static HTML setup](https://developers.cloudflare.com/pages/framework-guides/deploy-anything/) · [Branch controls](https://developers.cloudflare.com/pages/configuration/branch-build-controls/) · [Plan limits](https://developers.cloudflare.com/pages/platform/limits/)
- Grant created the preview and reported successful deployment; record and verify deployed revisions in Cloudflare. Keep a known-good revision for rollback. The preview requires only static hosting and a scoped GitHub connection.

## v0.3 hosted backend plan

Keep both Pages sites on the synthetic interface. For an authenticated pilot, package the existing FastAPI app and the static frontend assets together and serve protected analytics from the same HTTPS origin as the pilot UI. Use a relative API URL and an authenticated server session. Keep the API out of cross-origin browser requests from the public Pages sites. The existing local server stays on loopback.

| Platform | Compatibility and operations | Identity and secrets | Cost considerations |
|---|---|---|---|
| Cloudflare | Keep Pages for the static preview. FastAPI can run in a Container behind a Worker, adding a separate routing and deployment layer. | Apply Cloudflare Access at the edge, validate identity server-side, and inject scoped secrets. Google identity still needs a keyless federation design. | Containers require Workers Paid and meter compute, memory, disk and transfer. [Containers pricing](https://developers.cloudflare.com/containers/platform/pricing/) |
| Google Cloud Run | Deploy the existing Python container with separate development and production projects. Scale to zero for a low-traffic pilot. | Use IAP for invited users, application-level authorization, a dedicated Google workload identity, and Secret Manager for credentials requiring storage. | Model CPU, memory, requests, egress, logs and secret access. Keep minimum instances at zero and cap maximum instances. [IAP](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run) · [Run pricing](https://cloud.google.com/run/pricing) · [Secret Manager](https://docs.cloud.google.com/run/docs/configuring) |
| Render | Native Python or Docker with managed HTTPS and Git deploys. Straightforward alternative for a synthetic pilot. | Build OIDC/session handling into the app. Use secret files or environment settings and validate keyless Google credential support before live use. | Free services idle and are intended for previews. Price an always-on instance and datastore separately when needed. [FastAPI setup](https://render.com/docs/deploy-fastapi) · [Free limits](https://render.com/docs/free) · [Secrets](https://render.com/docs/configure-environment-variables) |

Prefer Cloud Run for an invited BrushBeats pilot because its runtime can use Google workload identity with no long-lived GA4 key. Require separate approval for the project, provider credentials and spending limits.

- Validate the signed user identity at the backend and map its subject to tenant membership. Use short-lived secure sessions, restrict cross-origin access, and enforce tenant, app and environment scope before resolving any provider credentials.
- Store memberships and environment bindings in an encrypted database. Scope all reads by tenant. Allow only an authorized admin to bind the provider's property and stream after verification. Keep credential references in the binding and secrets in a managed secret store.
- Record access decisions, action type, opaque actor/app IDs, timing and result category. Redact credentials, query payloads and provider rows. Proposed pilot retention is 30 days for audit logs and zero days for raw provider responses. Test expiration, deletion and account revocation.
- Before enabling live data, test with mock identities and providers for anonymous access, wrong tenant, altered property/stream IDs, production isolation, expired/revoked sessions, log redaction and retention. Verify origin restrictions, authorization, rate limits and rollback using a synthetic staging deployment.

## v0.4 implementation

The pilot image combines the generated static frontend with FastAPI at one origin. The build generator validates source checkout and deployment inputs, and each component serves its own immutable metadata. The single-tenant pilot verifies IAP assertions and checks the workspace/environment route before the provider adapter validates property and stream. The initial hosted configuration defaults to fixtures. See [DEPLOYMENT.md](DEPLOYMENT.md) for rollout, cost and rollback.

## v0.5 browser application settings and GA4 simulation

The browser store extends the existing application records in place. Legacy settings and the selected app/environment are preserved, and missing save timestamps and connection evidence remain blank. Saving commits the draft and its timestamp. Until saved, edits and simulated test results are kept in memory. A confirmation guards navigation that would discard the draft.

The GA4 manager uses separate, fictional catalogs for development and production. Each selected stream belongs to a property and has its own stream and measurement IDs. Simulated test evidence is scoped to that binding, persisted only with an application save, and invalidated when the binding changes. A successful test has a 24-hour simulated expiry. The browser has no provider endpoints, credentials, OAuth or real discovery. The existing local FastAPI connector and its separately authorized BrushBeats DEV binding are independent.

## v0.5 Google Ads design

CampaignRelay models an authorized account connection separately from the applications that use it. v0.5 documents the design and retains the synthetic simulator and fixture provider.

| Private server-side record | Key and role |
|---|---|
| Account connection | Tenant, environment, and opaque connection ID. Holds the actual Google Ads customer ID, optional manager login customer ID, and a credential reference. A connection can serve multiple applications in the same tenant and environment. |
| Application account binding | Tenant, application, environment, and connection ID. The application must have an explicit binding before it can resolve account data. Development and production bindings are independently approved, even when they point to the same external account. |
| Campaign mapping | Application binding plus Google campaign ID. The provider campaign is identified by the customer ID and campaign ID together. Require explicit ownership per account and environment. A campaign already mapped to another app is rejected until an authorized administrator resolves the conflict. |

Use composite foreign keys or equivalent server-side checks to reject cross-tenant and cross-environment references. For example, two production apps can share one connection while each report includes only its mapped campaigns. Never assign account-wide aggregate totals to an app. Unmapped campaigns stay out of app reports. Revoking a connection disables its bindings and reads. Keep account and campaign IDs in private server-side configuration, OAuth and developer credentials in managed secrets, and labels or opaque references in the UI. Public fixtures and browser-local demo configuration use fictional values only.

### Future authorized discovery

After separate approval, a server-side read-only adapter can call `CustomerService.ListAccessibleCustomers` to propose accounts the authorized identity can access directly. Manager descendants require an explicit, bounded hierarchy lookup such as querying `customer_client`. Direct access, discovery through a manager, and permission to bind an account are separate decisions. Discovery records candidates only. An authorized tenant admin must confirm the account and environment, then explicitly map campaigns to an app. Empty results, denied access, or revoked credentials must surface as disconnected or unavailable. [Accessible accounts](https://developers.google.com/google-ads/api/docs/account-management/listing-accounts) · [Manager hierarchy](https://developers.google.com/google-ads/api/fields/v25/customer_client)

Use a provider identity with read-only Ads permissions and a server adapter that exposes only the discovery/reporting methods. Future reporting checks membership and app binding before resolving credentials and filters reads to that app's campaigns. The OAuth scope alone is insufficient to enforce read-only app behavior. [Google Ads request authentication](https://developers.google.com/google-ads/api/docs/concepts/call-structure)

### Campaign simulation

Simulation remains a local calculation using assumed budget, CPC and conversion rate. The simulated approval state records a browser-local decision. There is no execution route, provider request, account binding, or spending authority associated with it. Tests for shared-account isolation, mapping collisions, discovery and revoked access must use mocks or fixtures before any real-account access is considered.

See the [v0.8 plan](V0.8.md) for current Google Cloud project access, the read-only adapter and the simulation acceptance gates.

v0.8 keeps the simulation calculation and draft store separate from the synthetic reporting service. The read-only reporting service validates scoped fixture bindings and ownership before issuing a fixture request and validates returned campaigns before aggregating. Any later real adapter must run behind server-side authorization and use private configuration.

The Stage C server-side probe in `campaignrelay.ads_trial` is a standalone boundary around an injected Google Ads Search method. The approved local runner would supply the privately bound advertiser and authorized scope. The probe checks scope and expiry, consumes one attempt, and validates the first page against the expected test advertiser without returning row data. The browser, API and approved v0.7 deployment have no path to this probe. [Stage C runbook](STAGE-C.md)

## Unified marketing intelligence

The [provider capability registry](PROVIDERS.md) separates server-owned capability descriptors from private resource bindings. Adapters translate bounded reads from official APIs, suitable official MCPs or future approved third-party services into typed evidence. The intelligence service checks the authenticated tenant, application, environment, approval and capability before any provider call. Keep source, reporting window, freshness, scope and coverage attached to each record so GA4, Ads, organic search and site health evidence can be evaluated together without combining unlike metrics.

The web workspace and the future CampaignRelay MCP service use the same intelligence operations and authorization rules. Organize the UI around the owner's goals and use expandable source details. A model, if separately approved, interprets questions and explains validated results. Provider permissions and expenditure remain outside the model and MCP tool surface. [v0.9 implementation plan](V0.9.md) · [Roadmap](ROADMAP.md)

`campaignrelay.intelligence_evidence` is the initial typed server contract for the future advisor. It validates source-specific metric names, collection context, reporting timezone, coverage, and currency on monetary values. A scoped review separates measured facts from fixtures and hypothetical estimates and flags differing report windows. It preserves each source independently so results cannot implicitly become funnel attribution or summed conversions. The current browser still uses its existing fixture service. Future web and authenticated MCP tools can share this contract after server authorization and adapter mapping.

The browser Marketing Advisor and profile editor use the shared deterministic service in `docs/marketing.js`. A request checks its tenant, application and environment against the service context before running an allowlisted operation. Suggestions consume saved profile inputs and call the existing local simulator. Future web, model and MCP clients should share server-issued scope and the same versioned input and output contracts. The browser's context is for demo isolation. See the [v0.8 tool contract](V0.8.md#shared-intelligence-and-future-mcp).

## v0.6 hosted pilot boundary

On the future pilot origin, **Pilot analytics** serves authenticated, server-bound BrushBeats development reporting. **Synthetic workspace** serves the existing browser-local demo and cannot change server authorization. The application permits authenticated top-level browser navigations after IAP redirects and rejects cross-site analytics API reads. IAP identity and scope checks still run on the navigated pages. Fixture mode remains the hosted default. Hosted live code already reuses the read-only ADC impersonation adapter, but remains behind the server's explicit live gate. [Provisioning proposal](DEPLOYMENT.md)

## v0.7 Growth Intelligence

The server constructs an application event profile and passes scoped aggregate snapshots to deterministic rules. The application reuses the existing authorization and rate limit on `/growth`. The public build renders the same presentation from synthetic inputs only. Findings and optional future interpretations are separate. No snapshots, provider responses or recommendations are persisted. [Implementation plan](V0.7.md)

## MCP and provider status

CampaignRelay is not itself an MCP server and the static SaaS prototype has no MCP integration. The desktop app currently connects to GA4 using the official Data API client directly; it does not call an MCP server at runtime. The separately maintained Google Analytics MCP connector is a development/reference integration and is not bundled as an application dependency. Codex may use connected GA4 MCP tools for authorized read-only diagnostics, but those tool calls are not part of the shipped app.

| Capability | Status |
|---|---|
| Static SaaS prototype | Complete v0.1.0; synthetic only |
| Browser-local application onboarding | Implemented on `develop`; demo-only settings, synthetic providers |
| Desktop fixture readiness workflow | Implemented locally; synthetic GA4, Ads, and Search Console evidence |
| Desktop live GA4 | Opt-in, read-only, fixed to BrushBeats Dev property `567114852`; verified web stream `16472964422` / `G-GH6EXCTYL4` |
| Live Google Ads / Search Console | Not implemented; fixture-only |
| CampaignRelay MCP server | Not implemented |
| External GA4 MCP connector | Separate development/reference tool; not in CampaignRelay runtime |
| Billing or live ad expenditure | Not implemented or authorized |

## Private Growth Advisor evidence ingestion

The public Growth Advisor loads only its bundled fixtures. The offline command `scripts/private_growth_advisor.py` has no browser upload, hosted route, provider client or cloud credential. It accepts versioned GA4 and Search Console aggregate envelopes, Stage D Ads reports, raw local Lighthouse reports, and normalized PageSpeed and CrUX reports. Its fixed ignored store is `.tokens/growth-advisor-private/`. It verifies current-user ownership and permissions, rejects linked files and caps report size.

Authorize import separately from the original provider read. Bind each report to a locally maintained authorization record with exact tenant, application, development environment, provider scope, approved dates where applicable, and artifact hash. Verify source identity, date range, and device or account scope against that record using a source-specific adapter. Missing provenance, an out-of-scope report, duplicate imports and expired authorization must fail closed. The first private implementation accepts development only. Any future production ingestion requires independent authorization, bindings and storage. A client field or a report claiming to be verified cannot grant access.

Normalize allowlisted aggregates into the shared evidence contract. Keep GA4 goals, Ads conversions and Search Console clicks as different measures. Keep Lighthouse and PageSpeed audit time and device separate from CrUX page-level P75 coverage and collection periods. Store no-data as an unavailable coverage record, with no fabricated dates or values. Mark evidence verified only after validation against the authorized artifact and scope. Coverage remains an independent complete, partial or unavailable state. Keep the original report timestamps, time zone, currency, coverage and tool version as applicable. No provider joins or inferred causation are required.

The store persists allowlisted normalized fields. Terminal status is generic and private values stay in the store. The database keeps a digest tombstone after deletion to reject replay. The operator retains control over original inbox files, approval documents and exports. Hosted ingestion, identity, storage and access require separate review and approval. The existing pilot configuration is outside this design.

### Local operator workflow

1. Run `python scripts/private_growth_advisor.py init` as the Windows user authorized to read the source. For a separately authorized import, create fresh files inside the protected `inbox/` and `approvals/` directories. On Windows, verify that the new files inherit only the current user's access and that the current user owns them. Write the exact approved artifact bytes and independently compare the source and staged SHA-256. On POSIX use mode 0600 for new files. Keep the original artifacts and their ACLs intact. Remove temporary import copies after a verified import or handle any retained copies under the same retention deadline.
2. The approval requires `schema_version: 1`, `approved: true`, `artifact` (a JSON basename), `sha256` (lowercase SHA-256 of the exact bytes), `scope` (`tenant`, `application`, `environment: development`), `adapter`, `binding`, `period`, `expires` and `retain_until`. The last two are offset-qualified timestamps. The operator writes the approval after verifying the source and scope.
3. Adapter IDs are `ga4-aggregate-v1`, `stage-d-ads-v1`, `search-console-aggregate-v1`, `lighthouse-json-v1`, `pagespeed-normalized-v1` and `crux-normalized-v1`. Bind GA4 to `property_id` and `stream_id`, Ads to `customer_id` and `campaign_id`, Search Console to `property` and `search_type: web`, and Website Health to `url` and `device`. Specify an inclusive `period` array of two ISO dates, or null for a CrUX result without a collection period. For lab records repeat the audit date at both ends. Add `reporting_timezone` for GA4, Ads or Search Console and `currency` for Ads. CrUX requires an offset-qualified `observed_at` from the verified operator receipt because existing normalized field reports lack a retrieval timestamp.
4. For the GA4 and Search Console envelopes, include `schema_version: 1`, `source`, `scope`, `binding`, `coverage`, `metrics`, `period`, `reporting_timezone` and `retrieved_at`. Use the source-specific metric names in the shared evidence contract. Keep provider measures distinct and use an empty metrics object for unavailable evidence.
5. Run `python scripts/private_growth_advisor.py import approval.json --tenant TENANT --application APPLICATION` only after approval. Run `python scripts/private_growth_advisor.py assess --tenant TENANT --application APPLICATION` to write the protected `assessment.json`. It includes summary, readiness, source confidence, freshness, coverage, priorities and prompts. Mapping and attribution decisions still require separate evidence.
6. Run `python scripts/private_growth_advisor.py purge` at retention deadlines or `python scripts/private_growth_advisor.py delete FINGERPRINT --tenant TENANT --application APPLICATION` for earlier scoped removal. Store operations exclude expired records and invalidate the saved assessment when records are purged or deleted. The assessment carries its earliest evidence expiry. Run purge before opening an existing assessment at or after that time. No background retention process runs automatically. Delete retained inbox and approval copies and any exports under the same policy.

See [docs/architecture.md](docs/architecture.md) for detailed boundaries and [STATUS.md](STATUS.md) for the current synchronization state.
