# Website Health · isolated Lighthouse workflow

The runner uses Lighthouse **13.0.0** and a fresh Chromium container and profile per device. It checks the requested and final URLs, device and version before saving allowlisted scores, findings and developer recommendations. Field evidence remains unavailable.

## Prepare and validate locally

Use Docker Engine 28+ with Compose 2.33.1+ and Python 3.11+. Run from the repository root in the shell with access to the local Docker engine. [Lighthouse 13.0.0](https://github.com/GoogleChrome/lighthouse/tree/v13.0.0) · [Docker internal networks](https://docs.docker.com/reference/cli/docker/network/create/#network-internal-mode---internal)

```sh
python3 scripts/run_lighthouse_audit.py --prepare
python3 scripts/run_lighthouse_audit.py
```

Preparation fetches dependencies and builds the images. During validation, the fixture gateway and browser join an isolated network without external egress. The runner checks the browser container's routing table and probes gateway denials before auditing a synthetic page once per device. No credentials or shared browser profiles are mounted. Chromium runs with its native sandbox disabled inside the restricted container.

Raw reports and sanitized findings stay under `.tokens/lighthouse/`. The fixture intentionally has an unlabeled input and no document title. Findings map these failures to concrete fixes and verification steps. Lab metrics do not substitute for field measurements.

## Separate approval for the public audit

Preparation is approved for `https://brushbeats.ca/`, one mobile audit and one desktop audit. After Grant approves execution, run `python3 scripts/run_lighthouse_audit.py --execute-approved-public`. The command requires a successful fixture pair and claims a single local attempt for the public pair. If execution fails, record any partial results and obtain approval before retrying.

Only the public gateway has an uplink. It accepts HTTPS tunnels exclusively to `brushbeats.ca:443`, rejects private or special DNS answers, and connects using the checked numeric address. Plain HTTP, cross-origin redirects and third-party subresources are blocked. Same-origin requests can traverse the tunnel, and reports are accepted only when the final page exactly matches the approved homepage. Blocked third-party resources may affect results. Browser TLS verification remains enabled.

| Source | Role and limits |
| --- | --- |
| Local Lighthouse | First proposed lab implementation. Audit performance, automated accessibility, SEO and best practices with a pinned version and separate device profiles. Tool scores are diagnostic, and manual accessibility verification remains necessary. |
| PageSpeed Insights v5 | Optional managed lab baseline for separately approved public URLs. Confirm credential restrictions and project quota before enabling automated use. Google plans to discontinue its embedded CrUX field data. Keep URL and credentials out of logs. |
| CrUX API | Preferred field source. Requires a restricted API key, currently 150 queries/minute per project without charge. Ask for URL-level PHONE and DESKTOP records separately with P75 LCP, INP and CLS and the collection period. Leave insufficient URL coverage unavailable. Origin-level evidence requires separate authorization and explicit labeling. |
| Chrome DevTools MCP | Optional developer diagnostics in a separate browser context. No browser attachment to authenticated sessions or native application credentials. Keep it outside the app runtime and review diagnostic telemetry opt-outs. |

[PageSpeed Insights requirements](https://developers.google.com/speed/docs/insights/v5/get-started) · [CrUX API](https://developer.chrome.com/docs/crux/api) · [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp)
