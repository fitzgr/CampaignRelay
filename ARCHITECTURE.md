# Architecture overview

CampaignRelay currently has two separate implementations that share the repository:

1. **SaaS prototype (`main`, v0.1.0):** a static HTML application in `docs/index.html`, served by GitHub Pages. It uses synthetic sample data and browser-local campaign simulation. It has no backend, authentication, customer persistence, real AI calls, provider connection, checkout, or live advertising operation.
2. **Desktop/local app (`develop`):** a Python FastAPI application in `src/campaignrelay`. The default mode uses synthetic GA4, Google Ads, and optional Search Console fixtures. It provides an HTML report and JSON API. An opt-in live mode calls the official Google Analytics Data API Python client for the authorized BrushBeats Dev property, with an impersonated credential limited to `analytics.readonly`. Live GA4 access is dev-only; Google Ads and Search Console remain fixture-only.

## MCP and provider status

CampaignRelay is not itself an MCP server and the static SaaS prototype has no MCP integration. The desktop app currently connects to GA4 using the official Data API client directly; it does not call an MCP server at runtime. The separately maintained Google Analytics MCP connector is a development/reference integration and is not bundled as an application dependency. Codex may use connected GA4 MCP tools for authorized read-only diagnostics, but those tool calls are not part of the shipped app.

| Capability | Status |
|---|---|
| Static SaaS prototype | Complete v0.1.0; synthetic only |
| Desktop fixture readiness workflow | Implemented locally; synthetic GA4, Ads, and Search Console evidence |
| Desktop live GA4 | Opt-in, read-only, fixed to BrushBeats Dev property `567114852`; verified web stream `16472964422` / `G-GH6EXCTYL4` |
| Live Google Ads / Search Console | Not implemented; fixture-only |
| CampaignRelay MCP server | Not implemented |
| External GA4 MCP connector | Separate development/reference tool; not in CampaignRelay runtime |
| Billing or live ad expenditure | Not implemented or authorized |

See [docs/architecture.md](docs/architecture.md) for detailed boundaries and [STATUS.md](STATUS.md) for the current synchronization state.
