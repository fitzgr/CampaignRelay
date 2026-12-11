# CampaignRelay handoff — 2026-12-11

## Current milestones

- **Public production.** The latest verified release is v0.5.0 at `24fe6d5ba4f3512560a4aee0ba5162298ddf1ccb`. Public Pages uses synthetic data. [Release status](STATUS.md#releases-and-branches)
- **Private DEV pilot.** v0.7 hosted acceptance is complete on `campaignrelay-dev-pilot-v07-ops-93ed4bc` with authorized read-only BrushBeats DEV GA4. The approved v0.6 revision is the immediate rollback target. [Pilot status](STATUS.md#sustained-v07-cutover-december-5-2026)
- **Ads and organic growth.** The v0.8 Stage C test-account read and access cleanup are recorded. The Stage D real-advertiser adapter is mock-tested. The v0.9 development preview includes synthetic Organic Growth and Website Health reports. [Stage C](STAGE-C.md) · [Stage D](STAGE-D.md) · [v0.9 plan](V0.9.md)
- **Search Console.** The approved BrushBeats DEV connectivity test made one request and returned HTTP 200 in 607.8 ms with an empty response. The operator visually confirmed Cloud IAM impersonation grant revocation. Search Console Restricted reader removal is still pending confirmation. [Trial record](SEARCH-CONSOLE.md)
- **Lighthouse.** Grant accepted the completed Website Health trial at `dac9d4a8431d7e02766261f123343e973e87142e`. Performance scored 88 mobile and 98 desktop. Both scored 100 accessibility, 96 best practices and 91 SEO. Raw reports remain in ignored local storage. [Acceptance results](WEBSITE-HEALTH.md#brushbeats-bounded-trial-acceptance--december-6-2026)
- **Google Ads Stage D.** The bounded historical reporting trial returned a complete aggregate in two Search attempts. The private report matched the Console baseline at display precision. Historical approval is disabled and temporary credentials were discarded. [Stage D acceptance](STAGE-D.md#historical-trial-acceptance--2026-12-06)
- **Private Growth Advisor.** Grant accepted the offline BrushBeats Development assessment with one Stage D aggregate and both device reports from each of Lighthouse and PageSpeed. The existing 30-day deadline is January 9, 2027. [Acceptance results](STATUS.md#2026-12-10-private-growth-advisor-acceptance)
- **AI Discoverability & Agent Readiness.** Grant accepted the DEV assessment and separately approved the completed PROD slot. Each scope completed five reads and both approvals are closed. PROD permits the representative training crawler contrary to intent. Both ARD routes serve their homepage HTML. Actual user-initiated agent access remains unverified. The protected reports expire January 9, 2027. [DEV acceptance](STATUS.md#bounded-dev-trial-acceptance) · [PROD acceptance](STATUS.md#bounded-prod-trial-acceptance)
- **Private discoverability ingestion.** Grant accepted both completed pilots at `43d83dcd1c03de2e265b9d9f66f87ce7b9c7d4e0`. On December 11, Grant explicitly approved the exact DEV artifact and both scope bindings. The offline import and refreshed private assessment succeeded with six validated records, including partial AI Discoverability coverage. The approval was disabled and the staging copy and draft were removed; the original report and markers remain. PROD stays in protected comparison storage. The existing January 9, 2027 retention deadline is unchanged. [Private workflow](V0.9.md#private-import-and-offline-comparison)

## v0.10 synthetic keyword discovery

Market Research is implemented and locally validated on the v0.10 development branch. The four example profiles ship with editable English seed sets for Canada or Halifax. Unknown terms or unsupported geography/language combinations show a coverage gap. Applied queries are session-only and independent by application and environment.

Growth Advisor shows scoped fixture coverage and intent-review actions. Campaign Planner opens an unsaved Search draft for the selected environment and keeps its hypothetical CPC and conversion assumptions. Existing unscoped browser drafts remain available under Development. Production drafts use separate storage.

Local checks passed for 46 JavaScript tests, 191 Python tests, both static and pilot artifact builds, Ruff and mypy (24 source files). The coordinator reused the existing local Python environment and verified imports from the feature worktree. One dependency deprecation warning remains. Grant subsequently authorized tested synthetic DEV milestones to publish automatically via the existing free Cloudflare Pages build; all other deployment gates remain. Follow the [v0.10 roadmap](ROADMAP.md#v010--market-and-keyword-intelligence) for catalog scope and provider approval decisions.

## Windows CI private evidence fix

At accepted base `fac0f11e0cdad0cf7668bb24ec57d6d81419f11f`, GitHub Actions run `48782704367` passed Linux verification and the container build. Windows job `149975010730` failed in private-file verification. Both reported tests passed on the local Windows account before the fix. A synthetic probe showed the local child file inherited one current-user ACL entry and had the current user as owner. On Windows the token can supply a group owner independently of its inherited ACL, which is consistent with the runner failure. The hosted runner's actual owner SID remains unverified.

New pilot and advisor files now validate the inherited ACL and explicitly set and verify the user SID as owner before writing evidence. Validation of existing files stays strict. The focused tests cover exclusive and atomic writes and rejection of broad permissions before payload writes. Using the existing interpreter with this worktree's source, Windows passed 194 Python tests with one existing dependency deprecation warning. Ruff, mypy (24 source files), and 46 JavaScript tests passed. Hosted CI succeeded at the accepted revision. [CI run 48800751781](https://github.com/fitzgr/CampaignRelay/actions/runs/48800751781)

## v0.10 offline market contracts

The feature branch adds version 1 contracts for historical Keyword Planner metrics, budget-bound forecasts, relative Trends series and editable CampaignRelay assumptions. The fixture adapter validates exact application targeting and period, supplies coverage independently of numeric zero, and has no network transport. Market Research shows seed coverage and preserves the existing research and planner examples. [Contract semantics](PROVIDERS.md#v010-offline-market-contracts)

Local validation passed 215 Python tests, 46 JavaScript tests, Ruff, mypy across 25 source files, and static and pilot artifact builds. Imports resolved to the feature worktree using the existing interpreter. The Python suite reported one existing Starlette/AnyIO deprecation warning.

The coordinator will review this local commit for synthetic DEV publication. Review official method and response specifications, independent Keyword Planner entitlement, Trends terms and access, quotas, charges and field mapping before requesting an approved provider trial. Catalog expansion and research persistence remain product decisions.

## Public synthetic DEV publication

Grant approved automatic publication of tested synthetic DEV milestones to the existing free Cloudflare Pages project campaignrelay-dev (develop branch) on December 11, 2026. Use the existing Git-triggered build; do not use [CF-Pages-Skip] for an accepted synthetic milestone. Check local tests and builds, ensure no private artifacts or credentials are included, preserve the previous verified deployment revision, and verify the deployed build.json and header against the expected SHA. Record pending or failed verification explicitly. Intermediate or unaccepted changes may still use the skip flag. No extra spending, account settings changes, production promotion, private hosted deployment, provider access, or private evidence publication is authorized by this policy. The accepted rollback baseline is `3c900347893e82173ecae57bca749c2d83ebb740`. Its public synthetic DEV metadata and header matched at 2026-12-11 09:17:35 EST. [Public DEV preview](https://campaignrelay-dev.pages.dev/)

## Accelerated v0.10A priority

Grant approved offline preparation of Live Production Analytics. Reuse the existing authenticated pilot with separate DEV/PROD bindings and no additional spending. Prepare bounded production GA4 access and hosted acceptance for separate approvals. Public Pages remain synthetic. [Roadmap](ROADMAP.md#v010a---live-production-analytics-accelerated-priority)

## Outstanding confirmations and approvals

- Confirm in Search Console that the trial reader is absent from **Settings → Users and permissions** for the DEV URL-prefix property. Record the confirmation once available.
- Obtain separate approval for any further Search Console read or hosted integration. The completed connectivity test used its one-request allowance.
- The approved Lighthouse pair is complete. Any follow-up audit or retry requires separate approval. [Website Health runbook](WEBSITE-HEALTH.md)
- Grant confirmed removal of both temporary Stage D grants. The private report and infrastructure were preserved. [Stage D acceptance](STAGE-D.md#historical-trial-acceptance--2026-12-06)
- Grant accepted Website Health Phase 2 at `dd9ca8b5025f69043cacb8c9537b4481feb4b8e2` and confirmed deletion of both temporary API keys. All four trial slots are closed. [Trial acceptance](WEBSITE-HEALTH.md#phase-2-trial-acceptance--december-6-2026)

## Next development actions

1. Review the offline v0.10 contracts for coordinator publication and keep provider access approval-gated. Review BrushBeats corrections before proposing a separately approved regression capture in a new slot bound to the original report's hash. [Regression workflow](V0.9.md#separately-approved-regression-capture)
2. Apply the January 9, 2027 retention deadline to the assessment, stored evidence and retained Stage D import copies. CrUX coverage-only records remain excluded pending authoritative receipt timestamps for both devices. [Private evidence workflow](ARCHITECTURE.md#private-growth-advisor-evidence-ingestion)
3. Keep the v0.7 pilot's existing security reassessment deadline of January 4, 2027, or review sooner if a fix appears. [Pilot status](STATUS.md#sustained-v07-cutover-december-5-2026)
