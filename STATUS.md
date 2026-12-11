# CampaignRelay project status — 2026-12-11

## 2026-12-11 v0.10A priority

- Grant approved implementation preparation for private read-only BrushBeats production GA4 alongside DEV, using existing infrastructure and $0 additional spending. Production access and private hosted deployment remain separately approval-gated. Prioritize mock-tested analytics preparation before live market provider integration.

## 2026-12-11 synthetic DEV publication approval

- Grant approved automatic publication of tested synthetic DEV milestones to the existing free Cloudflare Pages project campaignrelay-dev (develop branch) on December 11, 2026. Use the existing Git-triggered build; do not use [CF-Pages-Skip] for an accepted synthetic milestone. Check local tests and builds, ensure no private artifacts or credentials are included, preserve the previous verified deployment revision, and verify the deployed build.json and header against the expected SHA. Record pending or failed verification explicitly. Intermediate or unaccepted changes may still use the skip flag. No extra spending, account settings changes, production promotion, private hosted deployment, provider access, or private evidence publication is authorized by this policy.
- Public synthetic DEV metadata and header match accepted revision `3c900347893e82173ecae57bca749c2d83ebb740` at 2026-12-11 09:17:35 EST. Preserve this revision as the rollback baseline for the next publication. Hosted CI succeeded. [CI run 48800751781](https://github.com/fitzgr/CampaignRelay/actions/runs/48800751781) · [Public DEV preview](https://campaignrelay-dev.pages.dev/)

## 2026-12-11 Windows CI private evidence fix

- Windows job `149975010730` failed in pytest on accepted base `fac0f11e0cdad0cf7668bb24ec57d6d81419f11f`. Linux verification and the container job passed in run `48782704367`.
- New private files validate their inherited ACL and explicitly set and verify the current user as owner before receiving evidence. Existing files still require the current user's SID and an owner-only ACL.
- Both reported failures passed on the local Windows account before the fix. After the fix, local Windows passed 194 Python tests with one existing dependency deprecation warning. Ruff, mypy (24 source files), and 46 JavaScript tests passed. Hosted CI subsequently succeeded at the accepted revision. [Handoff](HANDOFF.md#windows-ci-private-evidence-fix)

## 2026-12-11 v0.10 synthetic market intelligence

- The first synthetic slice added keyword discovery for BrushBeats, Cedar & Thread, Harbour Bike Repair and MapleDesk.
- Keyword fixtures report illustrative monthly demand, competition, CAD bid ranges and a separately normalized seasonal index. Growth Advisor consumes only matching-scope evidence and leaves advertising readiness based on its existing checks. Planner simulations retain separate assumptions and DEV/PROD storage.
- From accepted revision `3c900347893e82173ecae57bca749c2d83ebb740`, `feature/v010-market-intelligence` adds normalized v1 historical metrics, forecasts, Trends and simulation contracts. The scope, targeting, availability, period and forecast-budget checks run against offline fixtures. The browser now labels seed coverage and keeps the existing illustrative catalog and independent Planner drafts. Coordinator review and synthetic DEV publication are pending. [Handoff](HANDOFF.md#v010-offline-market-contracts)
- Local validation passed 215 Python tests, 46 JavaScript tests, Ruff, mypy across 25 source files, and static and pilot artifact builds. The existing Python interpreter imported from this worktree and reported one existing dependency deprecation warning during pytest.

## 2026-12-11 private discoverability import acceptance

- Grant separately approved the exact staged DEV artifact and both capture and receiving workspace bindings. Desktop Commander verified the staged and original SHA-256 fingerprints, enabled a short-lived local approval, ran the existing offline importer and regenerated the assessment. Six validated records are present, with the AI Discoverability record marked partial; advertising readiness remains under review.
- The local approval was disabled and the temporary staging copy and draft were removed after successful import. The original DEV report was preserved. All evidence remains in protected local storage. The assessment retains its existing earliest January 9, 2027 expiry; manual purge is required. PROD evidence was not imported.
- No live audit, provider request, extra spending, code change or deployment was performed.

## Private discoverability ingestion and regression workflow

- Grant accepted the completed DEV and PROD pilots at `43d83dcd1c03de2e265b9d9f66f87ce7b9c7d4e0`. The new versioned adapter preserves exact DEV capture scope, artifact fingerprint, revision, response receipts and retention. PROD remains outside private development ingestion and can be compared offline with DEV under each environment's intended policy.
- The original DEV report was staged as a byte-identical owner-only copy with a disabled draft approval. The draft records its original capture scope and the receiving private development workspace separately. No import or assessment update was run. The report keeps its January 9, 2027 deadline.
- Future regression slots require independent revision-bound fixture acceptance and a baseline hash. They preserve original reports and single-use markers and produce protected before-and-after comparisons. Tests used synthetic evidence. No new audit, provider request or deployment occurred. [Workflow](V0.9.md#private-import-and-offline-comparison)

## 2026-12-10 AI Discoverability & Agent Readiness Phase 2

- Grant accepted Phase 1 at `e1e50d25fdb67763930a53b6d1d4830655e30380`. Phase 2 adds a sealed worker, route-aware gateway, independent revision-bound approvals, single-use markers and 30-day owner-only capture and Growth Advisor reports.
- Both scopes completed the offline Docker fixture path with the pinned local image and sealed network. Synthetic tests cover managed crawler rules, denied DEV access, optional absence, malformed XML, SPA fallback, allowed and denied redirects, mixed public/private DNS answers, budgets, timeouts and bounded gzip decoding.
- The implementation commit used the Cloudflare Pages skip flag. The separately approved DEV and PROD trials are recorded below. Both execution approvals are closed. [Pilot commands and prerequisites](V0.9.md#local-prerequisites-and-commands)

### Bounded DEV trial acceptance

- Grant approved the DEV slot at runner revision `080b3b9e646bc5abbf4e4c84187c01aa57c15ada`. The revision-bound fixture acceptance and exact five-route scope matched. One local setup failure occurred before the slot was claimed. The subsequent run dispatched five HTTPS GETs with zero redirects or retries. All five returned HTTP 200. The approval is closed and the single-use marker is retained.
- The homepage returned HTML. The effective plain-text robots policy blocks traditional search, AI search and training crawlers as intended. The capture showed no marked CDN-managed block or Content-Signal directive. The wildcard also covers the evaluated user-initiated agent identity as a robots preference. Actual agent access remains unverified. The ordinary unauthenticated homepage request succeeded.
- The standalone sitemap returned valid XML for the checked scope. Its entry is crawl-blocked, which aligns with the declared DEV restriction. The sitemap was absent from the robots declarations. The plain-text llms.txt supplied a heading, summary and described links. The well-known ARD route returned the homepage HTML, a routing failure on an optional resource. A deliberate missing resource can return 404 or 410.
- The report and Growth Advisor findings are in owner-only local storage and expire January 9, 2027, at 19:17 UTC. The protected report retains the exact UTC deadline. No PROD slot, provider API, agent tool, website modification or deployment was executed.

### Bounded PROD trial acceptance

- Grant accepted the DEV assessment and independently approved PROD at `1e175a428897e79f4e402b4430657aae10904597`. The checkout differed from the DEV runner baseline only in acceptance documentation. The offline PROD fixture passed at the approved revision. Docker resolved the exact pinned cached image by its verified local image ID after the repository-qualified lookup failed. There was no registry pull or image substitution.
- PROD dispatched five HTTPS GETs with zero redirects or retries. All five returned HTTP 200. The ordinary unauthenticated homepage was available and its captured head advertised no ARD link. The effective plain-text robots policy allowed the evaluated traditional and AI search crawlers as intended. It also allowed the representative training crawler, contrary to PROD intent. No marked CDN-managed block or Content-Signal directive was observed. Agent access remains unverified beyond the delivered robots declarations.
- The PROD sitemap was declared in robots.txt and passed the XML and crawl-policy checks. The DEV sitemap also parsed successfully and its crawl restriction matches DEV intent. Both llms.txt files passed the structure and content checks. Both well-known ARD paths returned their respective homepage HTML. Address that shared routing issue independently of the environments' crawl policies.
- The protected PROD report and Growth Advisor evidence expire January 9, 2027, at 19:29 UTC. The report retains the exact expiry. PROD approval is closed and both single-use markers are retained. The comparison used the saved DEV report. There were no new DEV requests, provider API calls, agent tool invocations, website changes or deployments.

## 2026-12-10 AI Discoverability & Agent Readiness Phase 1

- Implemented the dedicated fixture view and scoped Growth Advisor evidence on `develop` from `0dc168ecd204cbb0491e114fa1b190b11536a98d`. All four business profiles have separate DEV and PROD checks. Intentional DEV restrictions produce no corrective actions.
- Validated redirect, response type, SPA fallback, schema, policy conflict, audit availability, recommendation and regression cases with synthetic tests. The frontend suite passed 41 tests and the pilot build suite passed nine. Local Chrome verified XML validation, navigation, environment switching and Growth Advisor rendering.
- Grant accepted the completed private Growth Advisor assessment. This work used synthetic fixtures and did not rerun the import. The bounded BrushBeats pilot awaits separate approval and a fixture-tested isolated runner. The development commit uses the Cloudflare Pages skip flag to prevent automatic deployment. [Phase 1 and pilot plan](V0.9.md#ai-discoverability--agent-readiness) · [Pages skip flag](https://developers.cloudflare.com/pages/configuration/git-integration/github-integration/#skipping-a-build-via-a-commit-message)

## 2026-12-10 private Growth Advisor acceptance

- Ran the existing offline importer from `1fe9f0fbe072748e753566fff2cf744245c2e705`. One of seven approved candidates passed validation and was imported into the BrushBeats Development workspace. The Stage D historical aggregate matched the saved trial binding, reporting dates and provenance. The importer verified the staged SHA-256 and preserved the original advertiser and campaign scope.
- Verified owner-only access to the generated local assessment after initializing the store under the Windows identity that can read the Stage D report. The 30-day retention deadline is January 9, 2027. Purge the store and remove retained import copies under the documented retention procedure. [Private evidence workflow](ARCHITECTURE.md#private-growth-advisor-evidence-ingestion)
- The follow-up verified that the original Stage D report is readable under the current Windows identity and passes owner-only ACL validation. The source trial directories have broader inherited ACLs and different owners. The readable PageSpeed report had inherited entries for other identities. The importer correctly rejects directly staged files with such ACLs. The original Stage D access error could not be reproduced under the current identity.
- Created new owner-only staging files for two Lighthouse and two PageSpeed reports and verified each staged SHA-256 against its original. All four passed scope, provenance, hash and permission validation. Removed the temporary copies after import. Original trial files and ACLs were preserved.
- Both local CrUX coverage records lack receipt timestamps, and their attempt markers record slot consumption only. Both remain excluded. The regenerated assessment has five artifacts across three of six evidence sources and inherits the January 9, 2027 retention deadline. Advertising readiness requires review of the development conversion event and Ads conversion mapping. GA4, Search Console and CrUX metrics remain unavailable.
- The Windows Python suite passed 162 tests using synthetic fixtures for private evidence.
- The acceptance run made no provider requests or deployments. Git records only the sanitized outcome.

## 2026-12-06 Search Console connectivity and revocation

- The initial local credential preflight stopped before dispatch. The subsequent approved BrushBeats DEV connectivity test made one request and returned HTTP 200 in 607.8 ms with an empty response. This confirms connectivity only. Search activity and finalized data availability remain undetermined.
- The operator visually confirmed removal of the trial service-account impersonation grant in Cloud IAM. Removal of the Restricted reader from the Search Console DEV URL-prefix property remains pending confirmation. [Trial record](SEARCH-CONSOLE.md#connectivity-only-trial--2026-12-06)
- Google Ads Stage D remains separately gated. [Handoff](HANDOFF.md)

## 2026-12-06 Lighthouse trial acceptance

- Completed the approved Lighthouse 13.0.0 trial on the BrushBeats homepage after container and network isolation checks passed. One mobile and one desktop audit received HTTP 200. Performance was 88 mobile and 98 desktop, with accessibility 100, best practices 96 and SEO 91 on both.
- Mobile LCP was 3.39 s versus 0.93 s on desktop. Both audits identified an HTML response at the robots route and unused first-party assets. Blocked font, telemetry and separate backend requests affected console results and may affect rendering metrics. Raw reports remain ignored locally. Any further audit requires approval. [Metrics and developer prompts](WEBSITE-HEALTH.md#brushbeats-bounded-trial-acceptance--december-6-2026)

Grant accepted the Lighthouse trial at `dac9d4a8431d7e02766261f123343e973e87142e`. The next milestone is Google Ads Stage D. Console setup and PowerShell credential delivery are documented against the existing runner. Isolated configuration and live execution await separate approvals. [Stage D runbook](STAGE-D.md)

## 2026-12-06 Google Ads Stage D private reporting

- Grant completed Console setup and verified Explorer access and direct Ads Read-only access. Read-only Cloud preflight confirmed the active reporting project, unlinked billing, both enabled APIs, an active reader with no user-managed keys, and one direct grant to the approved operator with only `iam.serviceAccounts.getAccessToken`. The actual reader is `campaignrelay-ads-reader`.
- A separately approved metadata-only Search completed in 1,017.3 ms and confirmed the approved real, non-manager advertiser, CAD, and an Eastern Time identifier. The exact time zone was recorded privately and offline configuration validation passed before the historical trial. The Ads grant displays **Never** for expiry and requires manual revocation along with the IAM grant. [Stage D runbook](STAGE-D.md)

### Historical reporting trial acceptance

- Completed the approved Stage D historical reporting trial. The first Search verified advertiser metadata and the second returned one complete campaign aggregate. Both Search attempts and report serialization took 830.3 ms after client setup. The private comparison matched the Console baseline after spend display rounding.
- Historical approval was closed, both attempt markers were retained, and temporary credentials were discarded. Grant confirmed revocation of the Ads Read-only grant and Cloud IAM token-minter grant. Stage D is closed. The ignored private report and infrastructure were preserved. [Stage D acceptance](STAGE-D.md#historical-trial-acceptance--2026-12-06)

## Website Health Phase 2

- Added PageSpeed Insights v5 lab and dedicated CrUX v1 field adapters, retained the isolated local Lighthouse workflow, and prepared a unified fixture view with priorities and developer prompts. [Website Health](WEBSITE-HEALTH.md#phase-2--pagespeed-insights-and-crux)
- Grant completed Cloud Console setup. Read-only preflight verified unlinked billing, both enabled APIs, API-only key restrictions and effective quotas. All four BrushBeats scopes passed offline checks. Execution approval is disabled, and no PageSpeed or CrUX calls were made. [Connectivity plan](WEBSITE-HEALTH.md#bounded-brushbeats-connectivity-plan)
- Completed all four Website Health trial slots and disabled the local approval. Both PageSpeed lab audits returned complete evidence. CrUX returned insufficient URL-level coverage for both devices. Grant accepted Phase 2 and confirmed deletion of both temporary API keys. [Trial acceptance](WEBSITE-HEALTH.md#phase-2-trial-acceptance--december-6-2026)

## Unified Marketing Intelligence

- Added the synthetic Growth Advisor for GA4, Google Ads, Search Console, Lighthouse, PageSpeed and CrUX. It shows an executive summary, scoped evidence, freshness and coverage, advertising readiness, priorities and developer prompts. Sources retain their own periods and metric semantics.
- Implemented offline private evidence ingestion and assessment with six versioned adapters, development-only binding, artifact hashes, private storage, replay protection and retention controls. Initial validation used synthetic fixtures. [Private evidence ingestion](ARCHITECTURE.md#private-growth-advisor-evidence-ingestion)
- Local inventory found one Stage D Ads aggregate, two isolated Lighthouse reports, two PageSpeed lab reports and two CrUX unavailable-coverage records. A saved GA4 report or importable Search Console aggregate was not found in the inventoried workspace. [Import outcome](#2026-12-10-private-growth-advisor-acceptance)

- Grant created **CampaignRelay Ads Reporting** (`campaignrelay-ads-reporting`). The runner accepts only that project and its dedicated reader. Remaining Console setup and the live trial retain separate approval gates.
- The opt-in local JSON report preserves campaign scope, period, currency, provenance and completeness. Synthetic fixtures distinguish a missing aggregate from a zero-activity row. Reports stay under ignored `.tokens/ads-stage-d/`. [Stage D runbook](STAGE-D.md)

## Releases and branches

| Track | Status | Source |
|---|---|---|
| SaaS v0.1.0 | Complete; public Pages site reported deployed and smoke-tested by Grant | `main`, release commit `f6e85bcf73c02212438ac48a22fc7fa0de37e2ba` |
| Desktop readiness prototype | Existing local implementation preserved and integrated into `develop` | Local commit `afd83dfd85dfb2826ad45af29d50acc3df621575` |
| v0.2 application onboarding | Merged and GitHub Pages deployment verified | [PR #1](https://github.com/fitzgr/CampaignRelay/pull/1), `df5b7101901e26302bb0aed7d58f5cb4788647a7` |
| v0.3 secure live analytics | Local implementation tested with mocks and the authorized BrushBeats Dev property | `develop` |
| v0.4 build transparency | Production Pages deployment and visible build identity verified | `main` at `e4d9c447b53a66ef699b21aaacdad16ccaaffd96` |
| v0.5 | Production Pages deployment and visible identity verified | [PR #3](https://github.com/fitzgr/CampaignRelay/pull/3), `24fe6d5ba4f3512560a4aee0ba5162298ddf1ccb` |
| v0.6 | Synthetic pilot preparation and read-only Cloud Run review | `develop` |
| v0.7 | Hosted acceptance complete for the private, single-user DEV pilot | `campaignrelay-dev-pilot-v07-ops-93ed4bc` |

The [production Pages workflow](https://github.com/fitzgr/CampaignRelay/actions/runs/47472614020) completed successfully for the v0.2 merge commit. The production URL returned HTTP 200 and included v0.2.0. The development preview also returned HTTP 200. Its Cloudflare deployment SHA was not verified in this pass.

[Production Pages](https://fitzgr.github.io/CampaignRelay/) now publishes through GitHub Actions from `main`. For v0.4.0, both the visible header and [build.json](https://fitzgr.github.io/CampaignRelay/build.json) confirmed PROD, main, the exact release commit, and the build time 2026-12-05 08:52:09 EST (America/Toronto). The header also displayed DEMO DATA. The [Production Pages workflow](https://github.com/fitzgr/CampaignRelay/actions/runs/47527308615) succeeded.

For v0.5.0, PR #3 merged approved candidate `642a3e3d456a8049e001dacdcc9efec854b50efd` and production CI succeeded. The public header and build metadata match the production merge SHA after restoring GitHub Actions as the Pages source and rerunning the approved [Pages workflow](https://github.com/fitzgr/CampaignRelay/actions/runs/47537470531). The rollout recorded the v0.5.0 release on `develop`.

The [development preview](https://campaignrelay-dev.pages.dev/) builds from `develop` using Cloudflare Pages. A development deployment is verified only when the public build.json and header both match the exact GitHub commit.

## Implementation status

- **SaaS prototype:** static synthetic UI in `docs/index.html`. v0.2 adds browser-local app configuration only; it has no backend, login, customer database, real AI, OAuth, billing, or live provider operations.
- **Application onboarding:** add/edit/remove/switch apps; separate production and development settings; seeded fictional BrushBeats and Sample SaaS; campaign simulations remain synthetic and no provider is connected.
- **Desktop fixture app:** local FastAPI HTML and JSON reporting with synthetic GA4, Google Ads, and Search Console connectors and readiness findings.
- **Desktop live GA4:** opt-in read-only Data API client. Fixed to BrushBeats Dev property `567114852`, verified web stream `16472964422` / Measurement ID `G-GH6EXCTYL4`; supports daily, Realtime, and bounded historical brushing reports.
- **Google Ads and Search Console:** fixture-only; no live reads or writes in CampaignRelay.
- **MCP status:** CampaignRelay is not an MCP server. The desktop app calls the official GA4 Data API client directly. The separately maintained Google Analytics MCP connector and connected GA4 MCP tools are development/reference diagnostics, not application runtime dependencies.
- **Billing and ad spend:** not implemented or authorized.

## Initial synchronization record

- Fetched `origin/main` at `f6e85bcf73c02212438ac48a22fc7fa0de37e2ba` and `origin/develop` at `c0e98fbdfdb8d003cb0ab461209ee2e71ef0a043`.
- Histories share a common ancestor. The desktop and SaaS commits had disjoint changed paths. Remote `develop` added `AGENTS.md` and `STATUS.md`, which overlapped with local untracked copies; those documents were compared and reconciled while preserving both versions' guidance.
- Local `main` remains unchanged at `afd83dfd85dfb2826ad45af29d50acc3df621575`; its desktop commit is included in `develop`. `origin/main` remains at the v0.1.0 release commit above.
- Desktop implementation and both remote branches' histories are integrated on `develop`. The synchronization baseline was published to `origin/develop` at `8c41b0275e772870534b0fa58f3dd5c0d9879673`; this status refresh is published as a subsequent fast-forward on `develop` only.
- Existing uncommitted desktop changes were preserved, tested, and committed on `develop`. No force-push or deployment was performed.

## Validation and next step

## v0.2 development validation

- Added application CRUD and browser-local environment/application selection in the public demo prototype. Data is sanitized to known fields; provider ID fields accept numeric IDs only. The UI makes no provider calls.
- Added a typed analytics provider seam in `src/campaignrelay/providers.py`; fixture mode is default and the live implementation delegates to the existing read-only BrushBeats Dev adapter.
- Desktop preview at `http://127.0.0.1:8090/` rendered successfully. Chrome responsive emulation at 400×802 showed a stacked mobile layout and horizontally scrollable navigation.
- Node onboarding tests: 4 passed. Ruff: clean. mypy: no issues in 6 source files. pytest: 18 passed (one existing Starlette deprecation warning). `git diff --check`: clean.
- `.env.example` contains only fixture defaults and an empty optional impersonation-target setting. No credentials or provider data were added.
- No Google provider queries, Ads calls/mutations, production analytics changes, billing, paid service provisioning, main merge, or deployment were performed.

## Onboarding review fixes

- Invalid provider IDs display field-specific feedback for the selected configuration field. Rejected edits preserve the previously saved application.
- Startup repairs a missing or stale application selection. It preserves identifiable saved apps and valid settings when other records are malformed, and restores the demo seeds if no app can be recovered.
- Validation passed on the local development preview at http://127.0.0.1:8090/ using Chrome mouse and keyboard events. Covered rejected GA4 and Ads IDs, preserved settings, a corrected save, reload with malformed storage and a stale selection, and workspace switching with the Development indicator visible.
- Automated checks passed with 8 Node tests and 18 pytest tests. Ruff and mypy passed. pytest reported the existing Starlette deprecation warning.
- Subsequently, Grant created the dedicated Cloudflare Pages development project and reported successful deployment. Configuration: branch `develop`, framework None, build command `exit 0`, output directory `docs`, repository root, no environment variables. Production GitHub Pages continues to track `main:/docs`. The initial deployment used the v0.2 development baseline; verify the hosted version and deployment SHA in Cloudflare. This is a static, synthetic preview only; no live analytics or credentials are hosted.

## v0.3 local validation

- Local FastAPI serves an analytics dashboard at `/analytics` with the fixture default, authenticated live reads, and explicit disconnected states. The public Pages sites remain static.
- Passed 25 Python tests with mocked provider requests, authorization and dashboard coverage, plus 8 Node tests, Ruff and mypy. In Chrome, onboarding loaded and campaign simulation completed at zero spend.
- On 2026-12-05, ran the read-only smoke test from `f0a110500ea5706356e7f824dd70fb1b685eea99` using the existing impersonation configuration. The connection probe confirmed the bound stream. Daily, seven-day and thirty-day reports returned live data with the ordered funnel available, and the Realtime request succeeded. The API rejected unauthenticated requests, production scope and a different stream before provider access. No analytics rows or credentials were retained in the repository.
- The hosted backend design is documented in [ARCHITECTURE.md](ARCHITECTURE.md). No live backend was provisioned.

## v0.4 build transparency and hosted pilot

- Local build reports v0.4.0-dev. The Cloudflare Pages development project was reconnected to GitHub and configured with the build command, `dist` output and `SKIP_DEPENDENCY_INSTALL=true` as documented in [DEPLOYMENT.md](DEPLOYMENT.md). Grant reported successful deployment and acceptance testing. The production Pages migration is complete.
- The local browser passed the frontend and backend header, exact SHA, history, onboarding and campaign simulation checks. Read-only BrushBeats Dev smoke tests passed for the connection, all reporting windows, ordered funnels and Realtime.
- The OCI image and startup/health CI job are prepared. The Cloud Run pilot has not been provisioned. The pilot proposal and cost model are in [DEPLOYMENT.md](DEPLOYMENT.md).

## v0.5 functional validation

- Browser-local application settings retain the editor on save and report per-app save time in Toronto. Chrome covered draft warnings, cancel, new app creation and safe migration.
- Separate simulated GA4 bindings retain saved status and show read-only success, failure and expiry. Chrome tested each state and observed only local requests. The desktop live adapter and advertising simulation remain separate.
- The PowerShell deployment runbook was syntax-checked on Windows and is ready for review. No Cloud Run resources or billing were enabled. [Deployment runbook](DEPLOYMENT.md)

## v0.5 release approval and next milestone

- Grant reported successful acceptance testing and explicitly approved v0.5 production promotion on December 5, 2026. CI run 47535381282 passed at the tested revision. Rollback baseline: `e4d9c447b53a66ef699b21aaacdad16ccaaffd96`.
- Next: v0.6 secure hosted development pilot, synthetic first, then separately authorized read-only BrushBeats DEV GA4. The existing Cloud Run proposal is not authorization to provision resources, link billing or enable hosted live reads. The verified v0.5 release entry is recorded on `develop`.

## v0.6 readiness

- Stage A found no dedicated CampaignRelay project in the accessible project list. One open billing account was visible. Existing BrushBeats impersonation configuration remains intact. Recommend a dedicated Toronto fixture pilot. [Proposal and approval gate](DEPLOYMENT.md)
- Stage B adds distinct authenticated pilot navigation and tests browser returns from IAP, wrong origins, signed identity and tenant boundaries, health and readiness, request limits, and live failure without demo fallback. A loopback Uvicorn and Chrome walkthrough with mock identity verified the two views, same-origin reporting, environment rejection, saved simulated bindings, history links and zero-spend simulation. Docker was unavailable locally, so the container check runs in GitHub CI.
- Stage C requires explicit cloud provisioning approval. Hosted identity, revocation, logging and rollback acceptance are pending an approved deployment. Stage E requires separate permission and verification. Today's partial-day GA4 report remains to be prepared and validated at that stage.

## Stage C infrastructure preflight

- Verified the existing dedicated project, required APIs, empty Toronto registry, keyless runtime account, open CAD billing linkage and operator permissions. No additional operator IAM grants are needed. Cloud Run is empty.
- The two monthly C$7.10 controls are operator-reported pending a Console review. The Budget API read was unavailable. The Cloud Run cap applies to estimated gross service costs and resets monthly.
- Verified WSL2 and the active hypervisor. Docker Desktop is absent. Verified the invitee's immutable subject locally without printing or storing it.
- Stage C awaits local Docker readiness, approval for registry upload and fixture deployment, and completion of direct IAP, external OAuth and the scoped service bindings. No cloud changes were made. [Runbook](DEPLOYMENT.md)

## Stage C local image and deployment gate

- Built the approved clean revision `4054bec62ed6dc5091caa590a1cfe6609b5da67a` locally on Docker Desktop 4.101.0 / Engine 29.10.1 for Linux AMD64. Local health and readiness passed. Both metadata records matched the approved SHA. Fixture mode was active and anonymous and spoofed unsigned identity requests received HTTP 401.
- Local Trivy 0.77.0 reported 0 critical and 59 high-severity package findings, including fixable Starlette, OpenSSL and zstd advisories. See [SECURITY.md](SECURITY.md). This is the scan of the approved local candidate, separate from any eventual registry digest.
- Both CAD safeguards were manually verified in Google Cloud Console on December 5. This supersedes the earlier unconfirmed status. Replacement candidates require a fresh local scan and approval before upload. Cloud Run, external OAuth, direct IAP and Stage D hosted tests remain pending. [Runbook](DEPLOYMENT.md)

### v0.6 Stage C deployment, December 5, 2026

- With explicit residual-risk acceptance, deployed the unchanged fixture image for `d81836bba0d3200ce7fa76f04b12bb69138e57af` to the Toronto pilot as revision `campaignrelay-dev-pilot-00001-k7l`. The pushed and resolved registry digests match the approved local ID `sha256:0d849d3783550335344b62214ff16704564befc72e890f644d439966a22994c9`. Both the pre-upload scan and the scan pulled by registry digest reported 0 critical, 0 fixable high, and 47 remaining high package findings. Debian 13 published no fixes for the 11 remaining advisories at the time of review.
- The first revision took 100% of traffic with fixture mode, the dedicated keyless runtime identity, IAM required, and no public invocation grant. Both Cloud Run URLs returned 403 for anonymous dashboard, analytics report and build metadata requests before IAP setup. Direct IAP and external OAuth require the one-time Console setup. Invited browser acceptance, revocation, application audit logging and the full Stage D checks are pending. This is the first revision, so there is no earlier revision to roll back to.

### v0.6 Stage D verification, December 5, 2026

- The operator completed external OAuth in Testing and confirmed the invited browser rendered the dashboard, both build headers at `d81836b`, DEMO DATA and pilot navigation. The IAP API independently confirmed custom OAuth and one approved service invite. Cloud Run service IAM has only the IAP agent as invoker. The Console setup had disabled the invoker check, so it was restored with IAP active. The approved image and revision remained in place.
- Both service hostnames sent anonymous and unsigned-identity requests to sign-in (302). Cloud Logging recorded 200 responses on the dashboard and development connection route and 22 application audit lines matching the redacted format. The default log bucket has 30-day retention. Platform request logs in the sample included query strings, so platform URL retention still needs verification before Stage E.
- On December 5, the operator completed these observed hosted browser checks after the invoker IAM correction: invited sign-in and dashboard access; GA4 DISCONNECTED with “Live GA4 is disabled on this server”; cross-site access denied with “Same-origin access required”; production and unauthorized applications denied with “Application scope denied”; and incorrect property and stream denied with “This connection is restricted to the authorized development binding.”
- Added and read back a pilot-scoped Logging exclusion for new Cloud Run request entries whose URL contains a query string. The existing default bucket still retains logs for 30 days. Existing fixture logs age out under that policy. The routing rule preserves redacted application events and Cloud Audit Logs.
- Coordinated revocation and restoration, an uninvited sign-in attempt, and the expired-assertion hosted check require browser evidence. Local expiry coverage uses a test signing key. Stage E remains gated. [Stage D checklist](DEPLOYMENT.md#5-verify-security-before-using-the-pilot)

### Styled fixture candidate

- The hosted analytics dashboard adopts the synthetic workspace’s navy navigation, teal controls, white cards and responsive typography. The two build headers, fixture state, disconnected connection, and three reporting windows remain visible. Live metric and event presentation is covered by existing mock providers. The UI change preserves authorization and is prepared as a separate local image for approval.

### Styled fixture rollout and rollback, December 5, 2026

- With explicit approval, deployed immutable image index `sha256:6870652d98d2fabe71eac90247d47315970b414918b5e2be395b9bb9ccd66a85` from `2aba217ce7ad881279f011b333cd41cb9c0f9850` to `campaignrelay-dev-pilot-00002-4l9`. Registry inspection independently matched the uploaded index and the AMD64 manifest resolved by Cloud Run. The refreshed scan matched 47 HIGH findings across 11 advisories, with zero critical, new high or fixable high findings. The reassessment deadline remains January 4, 2027, or sooner if fixes become available.
- Verified 100% routed to the styled revision, 100% back to the original fixture revision `campaignrelay-dev-pilot-00001-k7l`, then 100% restored to the styled revision. Both hostnames required IAP at every step. Both revision images and their embedded frontend/backend SHAs were verified by registry digest. The unstyled rollback target remains available. Scoped IAM, custom OAuth, fixture configuration, keyless runtime identity, resource limits, health probes, the logging exclusion and 30-day retention were preserved. The manually verified billing rules were not changed.
- The operator confirmed the hosted styled dashboard around 15:04 EST. Both build headers showed `2aba217` and 14:53:01 EST, and the dashboard showed DEMO DATA and DISCONNECTED. The authorized IAP `NOT_SET` control displayed the dashboard. The `PAST_EXPIRATION` test displayed “Pilot authentication required” with no analytics. Cloud Logging recorded the styled revision’s redacted identity-denial event at 20:04:12 UTC, corresponding to the exact deployed handler’s HTTP 401 response. No corresponding query-bearing request URL was retained. The browser test was on the styled revision. Rollback verification used Cloud Run traffic state, registry metadata and signed-out probes.
- The first revocation window verified removal at 20:05:24 UTC and restoration at 20:08:16 UTC. The operator confirmed restored authenticated browser access at about 20:14 UTC, including both styled build headers and the fixture and disconnected indicators.
- The second coordinated revocation and restoration test passed. The sole service IAP invite was removed and the empty policy verified at 20:15:44 UTC. At about 20:18:44 UTC, the operator hard-refreshed the existing signed-in tab and saw Google's “You don't have access” page with no CampaignRelay analytics. The sole invite was restored and the exact policy verified at 20:19:08 UTC. At about 20:21 UTC (15:21 EST), the operator confirmed the authenticated styled dashboard, both build headers at `2aba217`, DEMO DATA and DISCONNECTED. Cloud Logging recorded a successful authenticated response on the styled revision after restoration.
- Stage D uninvited-account isolation passed in a separate operator-run Google browser session. Access was denied and no CampaignRelay analytics appeared. The operator did not record whether OAuth Testing or IAP issued the denial. Rollback passed at the Cloud Run control plane with IAP enforcement and both image identities checked. An invited browser walkthrough on the old revision would add end-to-end rollback evidence. If separately required, an IAP-layer-only denial test still needs a second identity that can pass the OAuth Testing gate. The fixture pilot remains active.

### Stage E local candidate

- Local implementation uses the existing read-only GA4 adapter with a dedicated proposed Cloud Run runtime and reader, explicit quota project, verified metadata identity, and 15-minute impersonated tokens. It adds partial-day Today and a stream-scoped Realtime dashboard, preserves exact configured event names, and reports ordered-funnel completion only when counts support it. Public Pages remain synthetic.
- The local candidate requires explicit approval of its exact image and residual vulnerabilities, the proposed IAM and API changes, and the first hosted DEV provider read. Cloud resources, GA4 permissions and hosted fixture traffic were left as they were. [Stage E implementation and approval gates](STAGE-E.md)

### Stage D formal acceptance and Stage E cloud preparation

- The operator formally accepted Stage D for the single-user development pilot, including the uninvited browser denial with its exact denial layer unrecorded. No additional test-account grant is required.
- The operator approved Stage E image `sha256:70f7096cafa035373fe0f16c6b6100f3e97893f7d06e640f8d45786fea74f0fa` at source `3c72b6a20baeba013d066e02be3c3490f0d2cfc8`. A newly downloaded Trivy database reproduced 47 high findings across 11 advisories with no critical, new high or fixable high findings. Debian 13 had no fixes listed. The review date remains January 4, 2027, or sooner if fixes become available.
- Created the two dedicated keyless Stage E identities in the pilot project, applied the reader-scoped custom access-token role, and granted the reader quota consumption in the pilot project only. IAM Credentials was already enabled. Enabled Analytics Data API in the pilot project. The Analytics Admin and Google Ads APIs are disabled.
- Uploaded the exact approved image and independently matched its registry index and AMD64 child digest `sha256:cd984cf123007a0120929503d23f4f202472f6e5da478764358dd555fefa48eb`. Cloud Run reports `campaignrelay-dev-pilot-stage-e-3c72b6a` ready, untagged and at 0% traffic. The exact image also passed local live-configuration readiness without a provider call. The styled fixture revision remains at 100%. The first read is gated on operator verification of the DEV-only Viewer grant and stream identity, followed by a coordinated IAP browser smoke test.

### Stage E controlled cutover, December 5, 2026

- The operator confirmed the dedicated reader has direct and effective Viewer on BrushBeats DEV property `567114852`, no role at the parent account, and no access on the production property. The verified DEV web stream is `16472964422` with measurement ID `G-GH6EXCTYL4`. Collection was active in the prior 48 hours and existing connector permissions were unchanged. No production analytics were queried.
- Reverified the exact ready Stage E revision, keyless runtime, reader-scoped token-minting and pilot quota permissions, IAP invite, invoker, APIs, logging exclusion, 30-day retention, resource limits and styled fixture rollback. Cut over 100% at 20:52 UTC to `campaignrelay-dev-pilot-stage-e-3c72b6a`. Both service hostnames required Google sign-in for anonymous dashboard/API requests and unsigned identity headers.
- The invitee's authenticated connection test, provider reporting windows and event/funnel checks, expired assertion, live isolation and authenticated log canary remain pending browser evidence. The approved fixture rollback target remains `campaignrelay-dev-pilot-00002-4l9`.

### Stage E first authenticated read, December 5, 2026

- The operator confirmed the first hosted read-only BrushBeats DEV retrieval at 15:53:51 EST. Readiness showed ready, the connection displayed LIVE GA4, and the authorized development stream showed observed evidence. The connection used 30 completed Toronto reporting days, November 5 through December 4. No report metrics, event values, credentials, or raw provider payloads were added to the repository.
- Cloud Logging corroborated HTTP 200 responses for readiness, connection and dashboard. All 19 sampled application audit entries matched the redacted format, and the sample contained no retained query-bearing platform request URLs. The exact query exclusion and 30-day retention were verified. Both service hostnames still sent unsigned callers to IAP sign-in. Cloud Run remains at 100% on the approved live revision with the sole invite, custom OAuth and invoker IAM enforcement in place.
- Stage E functional acceptance passed in the operator's signed-in browser on the approved live revision. All ten checks passed: Today (partial day), Daily, 7 completed days, 30 completed days, last 30 minutes, brushing, flossing, video, reminders, and ordered funnels. Report values are private.
- The operator confirmed all five signed-in browser denials on live revision `3c72b6a` at approximately 16:01 EST. Unauthorized application and production environment returned “Application scope denied,” unauthorized stream returned “This connection is restricted to the authorized development binding,” cross-site access returned “Same-origin access required,” and an expired signed IAP assertion returned “Pilot authentication required.” The expired-assertion screenshot showed both builds at v0.6.0-dev, commit `3c72b6a`, timestamp 15:36:51 EST. Normal authenticated access was restored.
- The operator completed all 15 planned BrushBeats DEV actions from 16:12 to 16:17 EST on December 5. The 16:18 Realtime inventory showed 13 of the 15 expected names. This verifies name coverage for the sampled stream window. Individual event delivery remains unverified. The [activity record](BRUSHBEATS-DEV-ACTIVITY-TEST.md) defines a targeted reminder transition retest and the processed December 5 comparison.
- The live audit window showed redacted scope denials, an authenticated route returning 403 at 16:00:37 EST, an identity denial at 16:01:23 EST, and a later admitted 200 at 16:01:55 EST. The deployed code returns 403 for scope, stream and cross-site denials and 401 for assertion rejection. Individual browser status codes were not captured. Scope audit entries deliberately omit the rejected scope, and the cross-site handler returns before application audit logging. The configured query-string exclusion was independently reverified, with 30-day default retention and zero retained query-bearing URLs among 24 platform request entries in the sampled live window. This corroborates the browser results and exclusion behavior without tying an excluded request to a retained URL.
- The approved v0.6 single-user live pilot passed functional and hosted browser security acceptance. The two unverified reminder events and the processed December 5 comparison remain BrushBeats DEV analytics follow-ups. Keep the January 4, 2027 vulnerability reassessment deadline, or reassess sooner if fixes become available. Keep the styled fixture rollback available. A replacement deployment or production promotion requires separate approval.
- A replacement reporting build adds source-verified music and reminder rows, separates optional namespaced video diagnostics from the primary video rows, and explains GA4 event coverage and freshness in both reporting views. It requires exact-image scan review and separate deployment approval. The currently approved live revision remains active.

## v0.7.0-dev Growth Intelligence

- Stage A analytics health, Stage B opportunity analysis and the deterministic Stage C provider are implemented with an initial same-origin dashboard. The static development preview uses a synthetic snapshot of the same UI. Advertising readiness is measurement-only. See [V0.7.md](V0.7.md) for evidence rules, next milestones and the rollout gate.
- The approved v0.6 live pilot and its two fixture rollback revisions are preserved. Reminder instrumentation and the processed December 5 comparison are independent v0.6 follow-ups.

### Toronto fixture staging, December 5, 2026

- Staged approved v0.7.0-dev source `628806ba2e4f8ac4ce3cc3e9e7e114f3b543f5d4` on untagged revision `campaignrelay-dev-pilot-v07-fixture-628806b` with zero traffic. The registry index is `sha256:8a906b9add7312f3cc69dccbd2b54c876280029a7d3e4352d94f894940dcf6b8`. Cloud Run resolved AMD64 manifest `sha256:24fb861cc96b1b34f30d5a280aacc7c2f50dcf7b0627b7d86885cde1e76e28eb`.
- The control plane reported Ready and ContainerReady, with Active false. The configured startup check remains `/ready`. The exact local container passed health, readiness and build identity checks. The untagged hosted revision has no separate browser endpoint for a direct application check.
- The revision uses the existing fixture service account and fixture mode. Its live enablement and provider impersonation settings are absent. Direct IAP, invoker IAM, 30-day retention, and the query-string log exclusion were reverified without a policy change. Limits remain 1 vCPU, 512 MiB, concurrency 8, timeout 50 seconds, request-based billing, scale to zero and one maximum service instance. Budget controls were left as configured.
- The v0.6 live revision `campaignrelay-dev-pilot-stage-e-3c72b6a` remains at 100%. Both fixture rollback revisions are Ready. [Proposed rollout](V0.7.md#hosted-rollout-approval)

### Authenticated fixture acceptance and live candidate

- The temporary fixture endpoint returned Google sign-in redirects for unsigned dashboard, build, health and connection requests. The operator passed all 13 signed-in browser checks, including both build identifiers, DEMO DATA, all Growth Intelligence sections, reporting windows, recommendation evidence, narrow layout and the DISCONNECTED fixture connection.
- Removed the temporary revision tag. Its former health URL returned HTTP 404, and both requested and observed routing showed no tags and 100% of normal traffic on the v0.6 live revision.
- Staged `campaignrelay-dev-pilot-v07-live-628806b` at zero traffic with no tag. It uses the verified `628806b` AMD64 manifest and the same keyless runtime, reader, quota project and IAP settings as the approved v0.6 live revision. The scoped reader token role and its existing binding were verified without changes. Cloud Run reported Ready and ContainerReady, with Active false. The startup probe performing configuration checks remains `/ready`. No GA4 reports were requested.
- All fixture revisions remain Ready. IAP, invoker policy, redacted logging and retention, and resource limits were reverified. The authenticated live smoke test and any traffic change require further approval.

### Controlled v0.7 live smoke, December 5, 2026

- The temporary review route required Google sign-in for unsigned requests. With the invited identity, the operator passed the Daily, seven-day and thirty-day Growth Intelligence views, the LIVE GA4 connection check, both build identities, event coverage, acquisition channels, new and returning users, feature adoption, ordered funnels, recommendations and advertising readiness. The operator also passed the unauthorized application, production environment and incorrect stream checks. Browser status codes, timings and start/finish times were not recorded.
- Retained candidate logs show activity from about 17:45 to 17:49 EST. The two retained `/growth` HTTP 200 requests took 1.76 and 2.63 seconds at Cloud Run. Two `/analytics` HTTP 200 requests took approximately 0.96 seconds each. These are server observations. Query-bearing requests are excluded, so individual Daily, seven-day and thirty-day browser timings and the connection response could not all be recovered.
- The 23 application audit records matched the expected redacted format. None of the 17 retained platform requests contained a query string. All 13 retained HTTP 403s were browser favicon requests. They do not independently corroborate the three operator-confirmed scope denials. Those individual deny statuses remain unverified from logs.
- Actual GA4 quota tokens and hosted provider failure handling remain unverified. The image does not request per-call quota metadata, and no provider failure was observed. No additional provider requests were made to fill those gaps.
- Removed the temporary review tag and confirmed its former health URL returns HTTP 404. The live candidate is again untagged at zero traffic, and approved v0.6 remains at 100% of normal traffic. IAP, invoker IAM and the query logging exclusion with 30-day retention were reverified. [Sustained rollout gate](V0.7.md#hosted-rollout-approval)

### v0.7 operational acceptance candidate

- Added request-local Growth Intelligence RPC, timing and actual quota accounting and fixed categories for application, environment, stream, property and cross-site denials. The logging sink and retention are unchanged.
- Tested core provider failure and partial segment availability with isolated mocks. The prior functional smoke remains accepted. The [bounded final browser test](V0.7.md#final-bounded-browser-verification) covers only timings, quota accounting, individual deny statuses and redacted evidence. The replacement requires separate deployment approval.
- The operator accepted the exact image for upload and zero-traffic staging. The refreshed pre-upload scan matched the approved 47 HIGH findings across 11 advisories with zero critical and zero fixable high findings. The registry index `sha256:8a8add0b475b04405cf366e67609afe692ebeb477efc3e948e1c57f495cdad1d` matches the verified local image from `93ed4bcf7e40d77c9f57fd7c4f9e1c9f9773c7dc`. Cloud Run resolved the independently verified Linux AMD64 manifest `sha256:697e8a7aff3ace63e754223b26cd25acf4105cce295a59cae97d2aa72338412d`.
- `campaignrelay-dev-pilot-v07-ops-93ed4bc` reports Ready and ContainerReady, with Active false, zero traffic and no tag. It uses the existing approved keyless DEV identity and unchanged IAP, invoker, resource and logging settings. All prior rollback revisions remain Ready. The v0.6 live revision continues to serve 100% of normal traffic. No GA4 read was initiated. Authorization for a temporary IAP-protected endpoint and the bounded final authenticated test is pending.

### Final bounded operational verification, December 5, 2026

- The operator began the approved test at approximately 18:27 EST. Three redacted dashboard entries and matching application HTTP 200 audit events corroborated the Daily, seven-day and thirty-day loads. Server processing took 2.347 s, 2.344 s and 2.236 s respectively. Browser timings were not captured. Daily reported success. Seven and thirty days reported partial coverage while all provider RPCs succeeded. The telemetry does not identify which aggregate caused the partial state.
- The three loads made exactly 18 GA4 RPC attempts with all 18 successful. Quota metadata was present for all 21 Core reports and three Funnel reports. The provider reported seven Core and one Funnel token consumed per window, for 21 Core and three Funnel tokens total. Remaining balances were logged separately and never treated as consumption.
- The operator passed all four browser denial checks. Independent records corroborated the application, stream and cross-site categories. The retained unauthorized-application request returned 403 and the stream route's application audit recorded HTTP 403. The cross-site category was emitted by the 403 branch. An environment denial was not present in the redacted sample. The browser environment result remains operator-confirmed and the isolated middleware test covers the branch.
- All 16 application authorization audit entries matched the fixed redacted schema. The three operational entries contained only the expected fields. None of the eight retained platform request entries contained query strings. The logging exclusion and 30-day retention were reverified.
- Removed the review tag and confirmed HTTP 404 at the former route. No tag or traffic remains for the operational revision. v0.6 still serves 100% of normal traffic. [Sustained rollout gate](V0.7.md#sustained-rollout-gate)

### Sustained v0.7 cutover, December 5, 2026

- The operator accepted the environment-denial browser and isolated regression evidence. The operator reverified both C$7.10 safeguards through Console. The project budget displayed C$0.00 expenditure and the enforcement cap displayed approximately C$0.01 estimated expenditure with status Configured.
- Verified the approved registry index and AMD64 manifest, keyless DEV binding, scoped token role, IAP and invoker policy, 30-day retention, query exclusion, resource limits and rollback availability. The refreshed exact-image scan matched 47 high findings across 11 advisories with zero critical and zero fixable high. Keep the January 4, 2027 reassessment deadline, or review sooner if a fix appears.
- Routed 100% of private pilot traffic to `campaignrelay-dev-pilot-v07-ops-93ed4bc` at 18:40:27 EST. The 15-minute observation ended at 18:55:27 EST with routing and anonymous IAP enforcement intact and no observed rollback trigger. The approved v0.6 revision remains the immediate rollback target.
- The initial observation window yielded no signed-in dashboard requests, application audit entries, retained platform requests or billable instance-time samples. It produced no new authenticated latency, connectivity, partial-coverage, quota or cost measurements.
- After the window, the invited operator confirmed both build headers showed v0.7.0-dev at `93ed4bc` and the Daily dashboard showed LIVE GA4. The matching redacted Daily record completed at approximately 19:08:12 EST with application HTTP 200, 3.945 seconds of server processing, six successful RPCs, and complete provider quota accounting of seven Core and one Funnel token. The separate seven-day and thirty-day entries also returned application HTTP 200 with successful RPCs and partial coverage. They took 4.465 and 5.948 seconds and consumed seven Core and one Funnel token each. The six application audit entries matched the expected redacted format. None of the three retained platform request entries contained query strings.
- Hosted acceptance is complete for the single-user DEV pilot. The v0.7 operational revision remains at 100%, with v0.6 and the fixture revisions available for rollback. [v0.8 plan](V0.8.md) is ready for development review.

## v0.9.0-dev organic fixtures and v0.8 Stage D preparation

- Prepared the isolated Stage D runner, one-request exact-scope Search Console adapter, offline Lighthouse report workflow and typed evidence review for the future advisor. The operator confirmed ownership verification of the Search Console DEV URL-prefix property. Ads setup, further live reads and public URL audits remain separately gated. [Ads](STAGE-D.md) · [Search Console](SEARCH-CONSOLE.md) · [Website Health](WEBSITE-HEALTH.md)

- The develop preview adds synthetic Organic Growth reporting, lab and field Website Health evidence, and zero-ad-spend recommendations for four example businesses. Live Search Console, website audits and cross-provider evidence remain gated. [v0.9 plan](V0.9.md)
- The Stage D read-only reporting adapter passes mock tests. The real-account configuration, trial request and hosted deployment retain independent approval gates. [Stage D proposal](STAGE-D.md)

## v0.8.0-dev local advertising development

- Stage C passed its single approved non-serving test advertiser read on December 5, 2026. One Search returned exactly one matching test, non-manager advertiser row in 707.5 ms. The operator removed the Ads grant and the Cloud impersonation grant. Cloud IAM revocation and unlinked billing were independently verified without another token or Ads call. [Stage C acceptance](STAGE-C.md#revocation-and-completion)

- The expanded product roadmap covers paid and organic growth through v1.0. The [provider capability registry](PROVIDERS.md) documents access boundaries and deployment gates.
- Stage C's setup and bounded test read were separately approved and completed. Stage D for any real account remains a separate decision.

- Stage C preparation adds an unregistered, mock-tested server adapter for a single scoped Google Ads test-account metadata read. The [operator runbook](STAGE-C.md) gates Console setup and the first read separately. No APIs, credentials, Ads accounts or hosted revisions were changed.

- Stages A2–A4 add browser-local marketing profiles, four synthetic example businesses, deterministic recommendations, and guided prompts in the Marketing Advisor. Opening a suggestion creates an unsaved simulation and preserves saved drafts. Hosted MCP and natural-language model access remain gated.

- The synthetic workspace introduces CampaignRelay's intelligent marketing positioning. The About disclosure keeps longer descriptions optional and identifies conversational AI and MCP as planned capabilities. The build, application and environment selectors and DEMO DATA notice remain visible when it is closed.

- Stages A and B provide browser-local per-application campaign drafts, editable comparison scenarios, and scoped read-only fixture reports. See the [implementation and Stage C checklist](V0.8.md#stage-c-approval-checklist).
- The approved v0.7 private pilot, rollback revisions and C$7.10 safeguards remain in place. The v0.8 public build uses synthetic advertising data.

## Development synchronization

- Published tested implementation to `origin/develop` only. The preceding development pass did not merge or deploy to main. Grant subsequently approved promotion of v0.2.0; see the release PR and deployment history for the authoritative status. Rollback baseline: `f6e85bcf73c02212438ac48a22fc7fa0de37e2ba`. Next development: v0.5 authenticated hosted pilot and onboarding UX improvements. v0.4 promotion approved on December 5; rollback baseline `df5b7101901e26302bb0aed7d58f5cb4788647a7`. v0.4.0 production publication was verified and recorded in `releases.json` on `develop`. The production site's generated history picks up the ledger entry on a later approved release.
- Continue from `develop` after fetching and reading `AGENTS.md`, this file, `ARCHITECTURE.md`, `ROADMAP.md`, and `SECURITY.md`.

For local SaaS preview, run `python -m http.server 8000 --directory docs`. For the desktop app, use the README's fixture or explicitly authorized live-GA4 startup instructions.
