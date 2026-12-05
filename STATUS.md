# CampaignRelay project status — 2026-12-04

## Releases and branches

| Track | Status | Source |
|---|---|---|
| SaaS v0.1.0 | Complete; public Pages site reported deployed and smoke-tested by Grant | `main`, release commit `f6e85bcf73c02212438ac48a22fc7fa0de37e2ba` |
| Desktop readiness prototype | Existing local implementation preserved and integrated into `develop` | Local commit `afd83dfd85dfb2826ad45af29d50acc3df621575` |
| v0.2 | Not started; waiting for Grant's direction | `develop` |

The public site is <https://fitzgr.github.io/CampaignRelay/> and is served from `main:/docs`. Development hosting is not configured. Do not promote `develop` to `main` without Grant's approval.

## Implementation status

- **SaaS prototype:** static, dependency-free synthetic UI in `docs/index.html`. It has no backend, login, customer persistence, real AI, OAuth, billing, or live provider operations.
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

The current desktop implementation was checked with Ruff (clean), mypy (no issues), and pytest (17 passed) during this synchronization. The worktree was clean after the documentation and desktop baseline commits. v0.2 feature development has not begun. Read `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, and `SECURITY.md` before future implementation work.

For local SaaS preview, run `python -m http.server 8000 --directory docs`. For the desktop app, use the README's fixture or explicitly authorized live-GA4 startup instructions.
