# CampaignRelay — standing development instructions

## Session start and synchronization

At the beginning of every session:

1. Check the project path, `git status`, current branch, configured remotes, and local/remote commit SHAs.
2. Fetch remote changes and safely synchronize the current branch. Preserve local work. If histories diverge or paths conflict, inspect and report the conflicts before merging; never force-push or silently discard work.
3. Read this file and relevant project documentation before implementing changes.

GitHub is the shared source of truth. Local-only work is not visible to ChatGPT.

## Development and release workflow

- Develop and test new features on `develop` or a feature branch targeting it.
- Update `CHANGELOG.md` and `STATUS.md` after completing changes.
- Commit and push completed, tested work to GitHub; push development work to `develop`.
- Never force-push or silently discard local changes.
- Never merge, cherry-pick, deploy, or otherwise promote changes to `main` without Grant's explicit approval. Use a reviewed pull request for ordinary releases.
- Keep `main` as the stable public release branch. Do not merge `develop` into `main` without Grant's approval.
- Keep production and development independently configurable. Record tested commit SHAs and rollback targets before releases. Do not claim deployment without verification.
- End every development session with a synchronization report stating branch, local and remote SHAs, worktree status, tests, blockers, and deployment status/URL when relevant.

## Build identification and release histories

- Keep the visible build header on application pages. Show version, deployment channel, branch, exact commit link and copyable SHA, Toronto build time, and current analytics source. Keep the channel separate from the selected application's environment. Hosted frontend and backend identities are separate.
- Generate hosted metadata from the exact clean checkout and provider-supplied revision. Use UNKNOWN when provenance cannot be verified. Label dirty local builds. Never fetch GitHub HEAD to identify a deployment.
- Keep development commit history and approved production releases separate. Update the changelog for development work and update `releases.json` only with verified, approved production releases. Verify the public build and retain the known-good rollback revision before recording release completion.
- Grant approved automatic publication of tested synthetic DEV milestones to the existing free Cloudflare Pages project campaignrelay-dev (develop branch) on December 11, 2026. Use the existing Git-triggered build; do not use [CF-Pages-Skip] for an accepted synthetic milestone. Check local tests and builds, ensure no private artifacts or credentials are included, preserve the previous verified deployment revision, and verify the deployed build.json and header against the expected SHA. Record pending or failed verification explicitly. Intermediate or unaccepted changes may still use the skip flag. No extra spending, account settings changes, production promotion, private hosted deployment, provider access, or private evidence publication is authorized by this policy.
- Preserve synthetic public Pages builds. Follow [DEPLOYMENT.md](DEPLOYMENT.md) for metadata generation and keep the hosted pilot behind authenticated access.

## Project scope

- The v0.1.0 SaaS prototype and v0.2 application onboarding are complete; Grant approved v0.2 promotion. Read STATUS.md for the current release and next steps. Do not start a new version's feature work without Grant's direction.
- The SaaS prototype in `docs/index.html` is static and synthetic. Its simulation or approval UI is not a live provider action or security boundary.
- The local desktop FastAPI implementation is separate from the static SaaS prototype. Preserve its fixture workflow and opt-in read-only BrushBeats Dev GA4 integration.
- CampaignRelay itself is not an MCP server. Its desktop GA4 integration uses the official Google Analytics Data API client. The separate GA4 MCP connector is a development/reference integration, not a runtime dependency.
- Google Ads and Search Console remain fixture-only in the desktop app. No live ad expenditure or billing is enabled.

## Security and provider boundaries

- Preserve unrelated local changes and existing desktop MCP functionality. Inspect and sanitize files before importing them into this public repository.
- Never commit credentials, secrets, tokens, customer data, real analytics exports, or private provider payloads.
- Keep live provider access read-only and restricted to an explicitly authorized development property unless Grant authorizes a broader scope.
- Do not activate live advertising expenditure or billing without explicit authorization. Do not allow development to write to production analytics or advertising accounts.
- Before exposing live customer data through hosted interfaces, define authentication, tenant isolation, server-side authorization, secret storage, retention, and audit controls.
- No paid provisioning without explicit approval.
