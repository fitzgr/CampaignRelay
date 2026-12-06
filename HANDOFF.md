# CampaignRelay handoff — 2026-12-06

## Current milestones

- **Public production.** The latest verified release is v0.5.0 at `24fe6d5ba4f3512560a4aee0ba5162298ddf1ccb`. Public Pages uses synthetic data. [Release status](STATUS.md#releases-and-branches)
- **Private DEV pilot.** v0.7 hosted acceptance is complete on `campaignrelay-dev-pilot-v07-ops-93ed4bc` with authorized read-only BrushBeats DEV GA4. The approved v0.6 revision is the immediate rollback target. [Pilot status](STATUS.md#sustained-v07-cutover-december-5-2026)
- **Ads and organic growth.** The v0.8 Stage C test-account read and access cleanup are recorded. The Stage D real-advertiser adapter is mock-tested. The v0.9 development preview includes synthetic Organic Growth and Website Health reports. [Stage C](STAGE-C.md) · [Stage D](STAGE-D.md) · [v0.9 plan](V0.9.md)
- **Search Console.** The approved BrushBeats DEV connectivity test made one request and returned HTTP 200 in 607.8 ms with an empty response. The operator visually confirmed Cloud IAM impersonation grant revocation. Search Console Restricted reader removal is still pending confirmation. [Trial record](SEARCH-CONSOLE.md)
- **Lighthouse.** The approved mobile and desktop BrushBeats homepage audits completed with Lighthouse 13.0.0 after container and network checks passed. Performance scored 88 mobile and 98 desktop. Both scored 100 accessibility, 96 best practices and 91 SEO. Raw reports remain in ignored local storage. [Acceptance results](WEBSITE-HEALTH.md#brushbeats-bounded-trial-acceptance--december-6-2026)

## Outstanding confirmations and approvals

- Confirm in Search Console that the trial reader is absent from **Settings → Users and permissions** for the DEV URL-prefix property. Record the confirmation once available.
- Obtain separate approval for any further Search Console read or hosted integration. The completed connectivity test used its one-request allowance.
- The approved Lighthouse pair is complete. Any follow-up audit or retry requires separate approval. [Website Health runbook](WEBSITE-HEALTH.md)
- Google Ads Stage D setup, a bounded real-advertiser read, and any hosted rollout each require separate approval. Production promotion, billing activation and paid provisioning require explicit approval. [Stage D proposal](STAGE-D.md) · [Development instructions](AGENTS.md)

## Next development actions

1. Close the Search Console cleanup record after the reader removal is confirmed in Console.
2. Review the developer prompts for the robots route, mobile first paint and unavailable dependencies. The trial did not authorize website changes. [Developer prompts](WEBSITE-HEALTH.md#developer-prompts)
3. Keep the v0.7 pilot's existing security reassessment deadline of January 4, 2027, or review sooner if a fix appears. [Pilot status](STATUS.md#sustained-v07-cutover-december-5-2026)
