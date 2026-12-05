# CampaignRelay — standing development instructions

## Branches and deployment

- `main` is production. The current GitHub Pages site publishes `main:/docs` at https://fitzgr.github.io/CampaignRelay/.
- `develop` is the permanent integration and testing branch. All new features and fixes start there (or in feature branches targeting it).
- Development and production must be independently configurable. A separate development hosting endpoint is planned; local testing is available now.
- Never merge, cherry-pick, deploy or otherwise promote changes to main without Grant's explicit approval. Use a reviewed pull request from develop to main for ordinary releases.
- Keep a version and environment indicator visible in the app. Update development history on develop; update release history on promotion. Record tested commit SHA and rollback target before release.

## Synchronization: ChatGPT and desktop Codex

At session start inspect the current folder, git status, remotes and branch. Fetch origin, compare local and remote heads, and safely fast-forward when possible. Do not discard local changes, force-push, or silently merge unrelated histories. Report conflicts and preserve local MCP work. Read this file and STATUS.md before implementing.
At session end run appropriate tests, update STATUS.md and development/release history as appropriate, commit and push tested work to the intended branch. Report version, branch, local HEAD, remote HEAD after fetch, working-tree status, tests, blockers, and deployment URL/status. Do not claim deployment without verification. GitHub is the shared source of truth; local-only work is not visible to ChatGPT.

## Reference customer: BrushBeats

CampaignRelay development initially uses synthetic data or explicitly authorized read-only access to the BrushBeats development GA4 property (dev.brushbeats.ca). CampaignRelay production may eventually use explicitly authorized read-only access to the BrushBeats production GA4 property (brushbeats.ca). These are separate properties/configurations; verify routing and environment in every live request. Do not infer property IDs from the domain. No live connector exists in the v0.1 browser demo.

## Security and spend

- Simulation is the default in both environments. No live advertising or payments until supported and separately authorized by Grant.
- Do not allow development to write to production analytics or advertising accounts. No live ad spend from development.
- Production live advertising requires applicable API access and policy compliance, customer authorization, a server-side approval workflow, budget validation, audit records and explicit campaign-specific authorization. A browser demo approval is not authorization.
- Use separate server-side configuration, credentials, storage and access controls for each environment. Never put secrets, customer data, real analytics exports or sensitive IDs into this public repository or browser bundle.
- Implement secure authentication, tenant isolation, property-level authorization and protected server-side data access before exposing live customer data through any hosted interface.
- Preserve the desktop MCP code and unrelated user changes; inspect and sanitize before importing code into this public repository.
- No paid provisioning without explicit approval.

## Next work

Reconcile existing desktop CampaignRelay code with this repository, then implement v0.2 application onboarding in develop, preserving v0.1 behavior. See STATUS.md and SAAS-PROTOTYPE.md.
