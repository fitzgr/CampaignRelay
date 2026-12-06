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
- The local Stage E candidate pins the allowed Cloud Run service, runtime account, Analytics reader and quota project. It rejects credential file and metadata endpoint overrides, requires Compute Engine-style ADC with the expected project and checks the attached identity through Google metadata before impersonation. It mints 900-second tokens scoped to `analytics.readonly`; fixture revisions retain their separate runtime without GA4 access. [Proposed roles and rollout](STAGE-E.md)
- Keep the pilot frontend and API on one origin. A browser returning from IAP may navigate to an HTML page with a valid signed assertion. Cross-site API requests remain rejected. Apply no-store and a restrictive content policy, block cross-site browser reads, bound query size and admission, and use bounded provider RPCs. Configure platform log retention and exclusion before live use. [Deployment proposal](DEPLOYMENT.md)

## Stage C candidate scan

Local Trivy 0.77.0 scanned the Linux AMD64 image built from `4054bec62ed6dc5091caa590a1cfe6609b5da67a` on 2026-12-05. It reported 0 critical and 59 high-severity package findings. Counts are per reported package finding and may include the same advisory in related OS packages.

- Starlette 0.45.3 findings include CVE-2025-62727, CVE-2026-48818 and CVE-2026-54283. The scanner reports a fixed version of 1.3.1 for the latest of those findings. Upgrade FastAPI and Starlette together and rerun the IAP and fixture regression suite. [Starlette reports](https://github.com/Kludex/starlette/security/advisories)
- Debian 13 OpenSSL findings include CVE-2026-107494 and CVE-2026-124709. Debian lists `3.5.10-1~deb13u1` as fixed. Trivy also identified a fixed update for the base image's zstd package, vulnerabilities in bundled Python packaging tools, and other OS findings without fixes in the scan database. [Debian OpenSSL update](https://security-tracker.debian.org/tracker/DSA-6682-1)
- The scan does not establish which findings are reachable in the pilot. Review a patched base and dependency build, rescan, and approve the exact replacement revision and image before releasing it. No paid scanner or hosted live analytics was enabled.

### Replacement image review

The replacement uses a digest-pinned Python 3.13 slim Debian 13 base, locked runtime wheels, FastAPI 0.165.2 and Starlette 1.10.0. The fresh Debian package layer updates OpenSSL to 3.5.10 and libzstd to 1.5.7+dfsg-1+deb13u1. The final runtime filesystem excludes pip, its bundled jaraco.context, wheel, setuptools and ensurepip. The original image had 59 high package findings across 19 advisories, with fixes for 12 package findings across eight advisories. The remediation scan with Trivy 0.77.0 and DB schema 2 (updated 2026-12-05 13:13 UTC) found 47 high package findings across 11 advisories, zero fixable highs and zero criticals. All eight formerly fixable advisories were absent. [Debian OpenSSL](https://security-tracker.debian.org/tracker/DSA-6682-1) · [Debian zstd](https://security-tracker.debian.org/tracker/DSA-6657-1) · [Starlette advisories](https://github.com/Kludex/starlette/security/advisories)

| Remaining HIGH advisories | Package findings | Potential applicability |
| --- | ---: | --- |
| CVE-2026-76642, CVE-2026-78408, CVE-2026-78409, CVE-2026-78410 | 36 | The util-linux findings concern mount or namespace operations. The pilot runs as an unprivileged user and does not invoke those operations. |
| CVE-2026-54369 | 1 | The ACL finding concerns local filesystem operations. The app does not manage ACLs or accept uploaded files. |
| CVE-2025-69720 | 4 | The runtime has ncurses and terminfo libraries. The HTTP pilot does not run a terminal interface or load untrusted terminal definitions. |
| CVE-2026-119373, CVE-2026-119374, CVE-2026-119379 | 3 | SQLite is present in the base. The fixture pilot does not use FTS5 indexes or accept SQLite databases or changesets. |
| CVE-2026-16742 | 2 | Trivy associates the systemd-homed advisory with systemd and udev libraries. The container starts Uvicorn and does not run systemd-homed. |
| CVE-2026-9538 | 1 | The Perl advisory concerns processing crafted tar archives. The pilot has no archive upload or Perl execution path. |

Trivy reports no Debian 13 fixes for these remaining findings. This reachability review is based on the fixture pilot's intended execution and does not establish exploitability. No findings were suppressed. [Debian security tracker](https://security-tracker.debian.org/tracker/) · [Scan and refresh procedure](DEPLOYMENT.md#3-build-and-smoke-test-locally)

On December 5, 2026, the pilot operator accepted the 47 residual HIGH findings for the single-user fixture pilot at source revision `d81836bba0d3200ce7fa76f04b12bb69138e57af` and local image ID `sha256:0d849d3783550335344b62214ff16704564befc72e890f644d439966a22994c9`. Reassess that exact image by January 4, 2027, when patch status changes, and before any live analytics. The acceptance is limited to this image and fixture mode. Any new HIGH or CRITICAL finding, newly available fix, or candidate identity change requires renewed review before deployment. [Exact digest reassessment](DEPLOYMENT.md#reassess-the-deployed-image)

The operator separately approved the styled fixture image from `2aba217ce7ad881279f011b333cd41cb9c0f9850` with image index `sha256:6870652d98d2fabe71eac90247d47315970b414918b5e2be395b9bb9ccd66a85`. The fresh pre-upload Trivy 0.77.0 scan (database updated December 5 at 19:07 UTC) matched all 47 accepted HIGH package findings across 11 advisories, with zero critical, new high or fixable high findings. The Debian 13 tracker still listed no available fixes. This acceptance applies to the exact styled fixture image only. Keep the January 4, 2027 deadline for both images and reassess sooner if patches or relevant advisories change.

The operator formally accepted Stage D for the single-user pilot and separately accepted the same 47 HIGH findings for the exact read-only Stage E image from `3c72b6a20baeba013d066e02be3c3490f0d2cfc8`, index `sha256:70f7096cafa035373fe0f16c6b6100f3e97893f7d06e640f8d45786fea74f0fa`. Trivy 0.77.0 refreshed database 2 before upload and reported zero critical, new high and fixable high findings. Debian listed no fixes. Keep the January 4, 2027 reassessment deadline, or reassess sooner if fixes become available. The acceptance applies to this exact image and the single-user DEV scope.

The reporting replacement at `636fae0e3c977b4d3d5a85650eb5a89304d490d6` was built locally for Linux AMD64 as image ID `sha256:c66f4036b918330e00515713af64c7c998b9f39c852d03ee5e66d4f60bca0b2a`. Trivy 0.77.0 with DB schema 2 updated December 5, 2026 at 19:07 UTC reported zero critical and zero fixable high findings. The 47 high findings across 11 advisories matched the deployed image's predeployment high findings by advisory, package, installed version and fix status. The local CycloneDX SBOM and scan were generated from this image. The prior risk acceptance applies to the deployed image. This replacement requires separate approval and remains local.

## v0.7 Growth Intelligence boundary

The same-origin pilot view inherits IAP, no-store, request limits, stream binding and redacted logging. Aggregates remain request-local and no data crosses into an AI service. The static Growth Intelligence snapshot uses synthetic inputs only. Any hosted replacement requires exact-image review and separate authorization. [Deployment gate](V0.7.md#validation-and-rollout-gate)

Growth operational entries include fixed report-window and outcome categories, RPC counts and durations, and quota counters only when the provider returns them. Application audit reasons distinguish route, application, environment, stream, property and cross-site denials without logging request paths, scope values, query strings, provider data or identity data. Retain the existing platform query exclusion and 30-day retention.

On December 5, 2026 the operator accepted the exact v0.7 image for fixture staging only. Trivy 0.77.0 with DB schema 2, refreshed at 21:49 UTC, found zero critical and zero fixable high findings. Its 47 high package findings across 11 advisories match the previously reviewed findings. The staged revision has the fixture identity and no traffic tag. Review again by January 4, 2027 or sooner if fixes appear. Live use and traffic changes require separate approval. [Staging evidence](STATUS.md#toronto-fixture-staging-december-5-2026)

## Google Ads boundaries

- v0.8 fixture reporting uses a read-only mock transport and explicit tenant, application, environment and campaign checks. The simulator has no transport dependency. Hypothetical budgets do not activate campaigns or billing. Public fixtures contain fictional campaign and account references. An approved Stage C test must separately verify a non-serving Ads test advertiser and the scoped credentials.
- Marketing profiles are browser-local demo data. Campaign discovery uses the profile alone, renders its text as text, and never visits a submitted landing page. The shared tool allowlist has no spend or mutation operation. Future MCP or model access requires binding each request to a server-authorized tenant, application and environment, plus output minimization and separately approved provider permissions.
- The Stage C probe has no registered route and accepts only an injected Search method. It enforces a development application scope, expiry, and one attempt per instance. It returns a fixed status without provider data. The [trial runbook](STAGE-C.md) requires separate setup and read approvals, an isolated Test-access project and an Ads-side Read-only role.

- Keep real Ads customer, manager and campaign identifiers in private server storage. Browser-local demo settings accept fictional identifiers only. Store credentials separately and redact identifiers, credentials and provider rows from logs.
- Google Ads remains synthetic in v0.5. No discovery, reads, campaign creation, mutations or spend during this version. Future read-only discovery requires specific account and environment approval, followed by explicit campaign-to-application mappings.

## Future SaaS work

Before customer data or real provider connections are introduced, define and review authentication, tenant isolation, server-side authorization, secret storage, retention/deletion, audit, rate limits, and incident response. A UI-only confirmation is not a security boundary. Financial actions require explicit authorization, server-side precondition checks, bounded previews, replay protection, and post-action verification.
# Browser-local onboarding

The v0.2 public prototype stores only allowlisted demonstration application settings in browser `localStorage`. It is not a production customer database or a security boundary. Never enter OAuth credentials, API keys, access tokens, or private customer data. Clearing the browser's site data removes those local demo settings. GA4 and Ads identifiers are inert demo labels, validated as numeric IDs, and are not sent to providers.

The `.env.example` file contains fixture defaults and an empty optional setting only. Do not copy credentials, tokens, raw provider responses, or customer data into `.env.example` or other tracked files.
