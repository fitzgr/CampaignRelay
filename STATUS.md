# Project status — 2026-12-04

| Environment | Branch | Version | Hosting |
|---|---|---|---|
| Production | main | v0.1.0 | https://fitzgr.github.io/CampaignRelay/ |
| Development | develop | v0.1.0 baseline | local preview; separate public hosting not yet configured |

Production release commit: f6e85bcf73c02212438ac48a22fc7fa0de37e2ba.
The public v0.1 site was confirmed working by Grant. Development was branched from that release. Both are currently static, simulated prototypes; no live GA4, Google Ads, billing, login, or AI calls. The desktop implementation has not yet been inspected or reconciled.

## Next: v0.2
1. Safely synchronize desktop Codex with GitHub and preserve the local MCP implementation. Inspect for secrets before committing anything.
2. Build application onboarding and separate production/development configurations using demo-only persistence.
3. Add visible environment/version indicators and a development history; retain existing dashboard, diagnostics and campaign simulator.
4. Test on develop and document results. Obtain Grant's approval before promotion.
5. Later, configure independent hosting and secure server-side connectors. Start with read-only BrushBeats development GA4, then explicitly authorize production GA4 once security and isolation are verified.

## Run development locally
After preserving/reconciling local work and checking out develop, from the repository root run:
```sh
python -m http.server 8000 --directory docs
```
Open http://localhost:8000/. Use a separate port or browser origin for production preview to avoid sharing local demo state when persistence is added.

See AGENTS.md for synchronization, security and release rules. Never expose real customer data in static public files.
