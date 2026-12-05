# Security and operating boundaries

## SaaS demonstration prototype

- `docs/index.html` is public, static, synthetic UI. It has no backend, login, customer data storage, provider credentials, billing, or real campaign operations.
- Its approval and campaign-planning flows are local demonstrations, not authorization controls.
- Never place secrets, tokens, customer data, or private provider payloads in this public repository or browser code.

## Desktop/local app

- Fixture mode is the default. Live GA4 is explicit opt-in and restricted to BrushBeats Dev property `567114852` and verified stream `16472964422`.
- The live adapter uses ADC as a source credential and impersonates the configured target with only the `https://www.googleapis.com/auth/analytics.readonly` scope.
- Keep live reads limited to the explicitly authorized development property. Never query production for routine development checks.
- Google Ads and Search Console remain fixtures. Do not add provider writes, spend, or billing activation without explicit authorization.
- Keep credential values in local environment/configuration outside Git. Do not print them, commit them, or include them in logs or test output.
- Sanitize API errors. Do not log raw provider rows, tokens, or user/session-level data.

## Future SaaS work

Before customer data or real provider connections are introduced, define and review authentication, tenant isolation, server-side authorization, secret storage, retention/deletion, audit, rate limits, and incident response. A UI-only confirmation is not a security boundary. Financial actions require explicit authorization, server-side precondition checks, bounded previews, replay protection, and post-action verification.
# Browser-local onboarding

The v0.2 public prototype stores only allowlisted demonstration application settings in browser `localStorage`. It is not a production customer database or a security boundary. Never enter OAuth credentials, API keys, access tokens, or private customer data. Clearing the browser's site data removes those local demo settings. GA4 and Ads identifiers are inert demo labels, validated as numeric IDs, and are not sent to providers.

The `.env.example` file contains fixture defaults and an empty optional setting only. Do not copy credentials, tokens, raw provider responses, or customer data into `.env.example` or other tracked files.
