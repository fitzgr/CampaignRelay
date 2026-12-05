# CampaignRelay SaaS prototype — v0.1.0

## GitHub Pages preview

The demo is a static, dependency-free application in `docs/index.html`.
In the repository's **Settings → Pages**, choose **Deploy from a branch**, **main**, **/docs**, then Save. After GitHub reports successful deployment, open https://fitzgr.github.io/CampaignRelay/.

For a local preview, from the repository root run `python -m http.server 8000 --directory docs` and open http://localhost:8000/.

## Smoke tests

- Open Overview and switch between BrushBeats and Sample SaaS; switch production/development and check that metrics and event lists change.
- In Event diagnostics, verify the example missing-event rows and copy the generated Codex prompt.
- In Campaign planner, submit CAD 50, 7 days, CAD 0.75 CPC, and 5% conversion rate. Expected daily budget CAD 7.14, approximately 67 clicks and 3.3 expected conversions.
- Approve the simulation: the status changes but spend remains zero. Edit a field or change the environment: the previous draft is cleared.
- Check Integrations and Plans: no live connections or checkout. Test at narrow mobile width.

## Scope and boundaries

All data is synthetic. No backend, real AI calls, OAuth, billing, live ad operations, or customer persistence are implemented. The prompt is generated locally from templates. Approval is only a local UI demonstration, not a security boundary. No secrets belong in this public repository or the browser bundle.

## Next phases

1. Preserve/import the existing desktop Codex connector code separately after reviewing its license, configuration, and secrets.
2. Introduce authenticated workspaces, tenant isolation and server-side authorization, then read-only GA4 integration.
3. Add real diagnostics, AI assistance and scheduled reporting with usage limits.
4. Add subscription entitlements and billing in test mode.
5. Add Google Ads planning and policy-compliant authorization, preview/approval, audit records, idempotency, and spending controls before any live writes.

The pricing is a hypothesis in CAD, not an active commercial offering. Existing repository license is unchanged.
