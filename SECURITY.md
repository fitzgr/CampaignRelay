# Security and operating boundaries

## SaaS demonstration prototype

- `docs/index.html` is public, static, synthetic UI. It has no backend, login, customer data storage, provider credentials, billing, or real campaign operations.
- Its campaign approval, mock GA4 discovery and connection-test flows are local demonstrations, not authorization controls. They do not issue Google requests or authorize the separate FastAPI connector.
- Never place secrets, tokens, customer data, or private provider payloads in this public repository or browser code.

## Desktop/local app

- Fixture mode is the default. Live GA4 is explicit opt-in and restricted to BrushBeats Dev property `567114852` and verified stream `16472964422`.
- The live adapter uses ADC as a source credential and impersonates the configured target with only the `https://www.googleapis.com/auth/analytics.readonly` scope.
- Keep live reads limited to the explicitly authorized development property. Never query production for routine development checks.
- Google Ads and Search Console remain fixtures. Do not add provider writes, spend, or billing activation without explicit authorization.
- Keep credential values in local environment/configuration outside Git. Do not print them, commit them, or include them in logs or test output.
- Sanitize API errors. Do not log raw provider rows, tokens, or user/session-level data.

## v0.3 local analytics

- In live mode, all reporting routes require a local HTTP Basic credential. The username is `brushbeats` and the process must receive a high-entropy ASCII password of at least 32 characters through `CAMPAIGNRELAY_LOCAL_ANALYTICS_PASSWORD`. The supported CLI binds live mode to loopback and ignores forwarded proxy headers. This credential belongs to the local process and browser prompt only.
- The server binds the local identity to the BrushBeats workspace, development environment, property `567114852` and stream `16472964422`. Report URLs can confirm this binding but cannot change it. Core, Realtime and funnel requests use the numeric stream filter.
- The CLI disables access logs. Live responses prohibit caching, and provider failures expose only sanitized categories. CampaignRelay does not persist analytics payloads or store ADC or impersonated tokens.
- Host the public synthetic interface separately. Local Basic authentication is scoped to the loopback development workflow. Hosted access requires the identity and tenant controls in [ARCHITECTURE.md](ARCHITECTURE.md).

## v0.4 hosted pilot controls

- Use signed IAP assertions with service audience, issuer, immutable subject, expiry and a revocation cutoff. The application has a single explicitly bound pilot tenant, app and development environment. Cloud Run outside pilot mode fails closed.
- Keep fixture mode as the first hosted revision. Enable hosted live mode only after separate authorization and verification of the IAP boundary, credential scope, property and numeric stream. Use keyless workload identity and the existing read-only adapter.
- Keep the pilot frontend and API on one origin. A browser returning from IAP may navigate to an HTML page with a valid signed assertion. Cross-site API requests remain rejected. Apply no-store and a restrictive content policy, block cross-site browser reads, bound query size and admission, and use bounded provider RPCs. Configure platform log retention and exclusion before live use. [Deployment proposal](DEPLOYMENT.md)

## Google Ads boundaries

- Keep real Ads customer, manager and campaign identifiers in private server storage. Browser-local demo settings accept fictional identifiers only. Store credentials separately and redact identifiers, credentials and provider rows from logs.
- Google Ads remains synthetic in v0.5. No discovery, reads, campaign creation, mutations or spend during this version. Future read-only discovery requires specific account and environment approval, followed by explicit campaign-to-application mappings.

## Future SaaS work

Before customer data or real provider connections are introduced, define and review authentication, tenant isolation, server-side authorization, secret storage, retention/deletion, audit, rate limits, and incident response. A UI-only confirmation is not a security boundary. Financial actions require explicit authorization, server-side precondition checks, bounded previews, replay protection, and post-action verification.
# Browser-local onboarding

The v0.2 public prototype stores only allowlisted demonstration application settings in browser `localStorage`. It is not a production customer database or a security boundary. Never enter OAuth credentials, API keys, access tokens, or private customer data. Clearing the browser's site data removes those local demo settings. GA4 and Ads identifiers are inert demo labels, validated as numeric IDs, and are not sent to providers.

The `.env.example` file contains fixture defaults and an empty optional setting only. Do not copy credentials, tokens, raw provider responses, or customer data into `.env.example` or other tracked files.
