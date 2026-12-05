# Roadmap

## v0.1.0 — completed

- Static, dependency-free SaaS prototype at `docs/index.html`.
- Synthetic overview, diagnostics, campaign-planning simulation, integration and plan screens.
- Public GitHub Pages deployment at <https://fitzgr.github.io/CampaignRelay/>, reported deployed and smoke-tested by Grant.
- No backend, real AI calls, OAuth, billing, customer persistence, or live ad operations.

## v0.2 — planned, not started

No v0.2 feature development has started. Wait for Grant's direction before implementation or scope commitments. Any future work must preserve the v0.1 public prototype and the desktop MCP-related functionality on `develop`.

Potential planning topics, not approved implementation tasks:

- Decide how the static SaaS prototype and local desktop app relate in the product architecture.
- Define identity, tenant isolation, authorization, data retention, and privacy requirements before introducing customer accounts.
- Review provider integration requirements and read-only validation before considering any provider actions.
- Define preview, explicit approval, execution, and verification controls before any financial or advertising operation.

## Out of scope until explicit authorization

- Live advertising spend, billing activation, or provider configuration writes.
- Merging `develop` into `main`.
