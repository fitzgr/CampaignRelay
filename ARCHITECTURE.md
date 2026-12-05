# Architecture overview

CampaignRelay currently has two separate implementations that share the repository:

1. **SaaS prototype (`main`, stable releases):** a static HTML application in `docs/index.html`, served by GitHub Pages. It uses synthetic sample data and browser-local campaign simulation. It has no backend, authentication, real AI calls, provider connection, checkout, or live advertising operation.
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

- Keep the public GitHub Pages release on `main:/docs`. The public release and `develop` keep their own commit histories. GitHub allows one Pages site per repository, so a GitHub Pages development site would require a separate repository. Its default URL would share the production origin and therefore browser storage. [GitHub Pages site limits and URL format](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)
- Use the dedicated Cloudflare Pages project `campaignrelay-dev` for the synthetic preview. Bind its primary deployment to `develop`, disable other branch previews, and publish the static files in `docs`. The project has a stable HTTPS hostname, <https://campaignrelay-dev.pages.dev/>, an independent deployment history and browser storage isolated by origin. The preview retains the v0.2 development label and visible application environment selector. [Static HTML setup](https://developers.cloudflare.com/pages/framework-guides/deploy-anything/) · [Branch controls](https://developers.cloudflare.com/pages/configuration/branch-build-controls/) · [Plan limits](https://developers.cloudflare.com/pages/platform/limits/)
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

See [docs/architecture.md](docs/architecture.md) for detailed boundaries and [STATUS.md](STATUS.md) for the current synchronization state.
