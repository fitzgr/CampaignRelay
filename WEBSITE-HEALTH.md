# Website Health · lab diagnostics and field measurements

## Phase 2 · PageSpeed Insights and CrUX

PageSpeed Insights v5 supplies remote Lighthouse lab diagnostics and ignores embedded field data. Local Lighthouse remains available. Its offline reviewer accepts `--normalized` for the same lab evidence shape. Lab records include device, audit time, Lighthouse version, coverage, metrics, scores and findings.

The dedicated CrUX v1 adapter requests URL-level PHONE or DESKTOP p75 LCP, INP and CLS. Its 28-day period describes aggregation, not sample counts. No-data responses have unavailable coverage and absent metrics. Partial records preserve the available measures, including reported zeros. Authorization, quota, transport and scope errors are separate statuses. There is no origin fallback.

The synthetic interface displays both lab sources and CrUX by device, with separate dates and coverage. Recommendations prioritize poor field vitals and include developer prompts with verification steps. [Core Web Vitals thresholds](https://web.dev/articles/defining-core-web-vitals-thresholds)

### Cloud configuration verified

Grant completed Cloud Console setup. Read-only Cloud checks verified active project **CampaignRelay Web Health** (`campaignrelay-web-health`, project number `83287135376`), no organization, unlinked billing and both enabled APIs. Key metadata confirmed **CampaignRelay PageSpeed** is restricted to `pagespeedonline.googleapis.com` and **CampaignRelay CrUX** to `chromeuxreport.googleapis.com`. Neither key has an application or IP restriction during this temporary trial. No key values were retrieved.

| API | Effective project quota |
| --- | --- |
| PageSpeed Insights API | 30 queries/minute and 25,000 queries/day |
| Chrome UX Report API | 150 queries/minute |

The effective limits were read using Cloud Service Usage. The four-slot trial cap still governs. Keep keys in an operator-controlled secret store and enter them only at the local masked PowerShell prompt. The runner accepts the matching key via stdin and sends it in `X-Goog-Api-Key` over TLS to the fixed Google hostname. Keep keys out of chat, URLs, arguments, browser code, logs and Git. Stop if header authentication fails. Revoke the trial keys after use. [Cloud quota metadata](https://docs.cloud.google.com/service-usage/docs/reference/rest/v1beta1/services.consumerQuotaMetrics/list) · [Google API key guidance](https://docs.cloud.google.com/docs/authentication/api-keys-best-practices)

### Bounded BrushBeats connectivity plan

Target `https://brushbeats.ca/` only. Propose at most one PageSpeed and one CrUX request per device, four total if all slots are approved. PageSpeed requests performance, accessibility, best practices and SEO with a 90-second socket timeout. CrUX uses a 10-second socket timeout. The transport uses no redirects, proxies or retries. PageSpeed runs in Google's managed environment and the result must match the exact requested and final page and device.

Offline scope checks passed for all four slots. The ignored `.tokens/web-health/approval.json` holds the fixed target and trial gate.

After separate execution approval, retain only the approved slots in that file, set `execution_approved=true` and set an ISO 8601 expiry within 15 minutes. Run only the approved commands below from the repository root in PowerShell 7. The wrapper checks the slot and expiry before prompting with `Read-Host -MaskInput`, delivers the named key through stdin and clears the local variable when the runner exits.

    .\scripts\invoke_web_health_trial.ps1 -Provider pagespeed -Device mobile
    .\scripts\invoke_web_health_trial.ps1 -Provider pagespeed -Device desktop
    .\scripts\invoke_web_health_trial.ps1 -Provider crux -Device mobile
    .\scripts\invoke_web_health_trial.ps1 -Provider crux -Device desktop

Run the commands one at a time. Stop on an unexpected result and preserve all attempt markers. A CrUX no-data result is a valid connectivity outcome. Normalized results stay in the ignored trial directory and raw responses stay in memory. Record sanitized status, timing, request count and coverage. Disable approval after execution and revoke the keys. No PageSpeed or CrUX requests were made during preflight.

### Phase 2 trial acceptance · December 6, 2026

Both PageSpeed audits returned HTTP 200 with complete normalized lab evidence. All four approved slots have a local attempt marker and saved result. Desktop CrUX was dispatched once in a fresh, separately approved window after its original window expired. Execution approval is disabled, and no trial slots remain. Per-request elapsed times were not captured in the saved reports.

**Field coverage.** The dedicated CrUX API returned no data (HTTP 404, `NOT_FOUND`) for both the mobile and desktop URL-level queries. Both devices have insufficient coverage for the exact homepage. There are no field P75 values or collection dates to compare. The trial made no origin fallback.

| Lab metric | Mobile PageSpeed / local | Desktop PageSpeed / local |
| --- | ---: | ---: |
| Performance | 95 / 88 | 99 / 98 |
| Accessibility | 100 / 100 | 100 / 100 |
| Best practices | 96 / 96 | 100 / 96 |
| SEO | 91 / 91 | 91 / 91 |
| FCP | 1.66 / 2.61 s | 0.45 / 0.70 s |
| LCP | 1.66 / 3.39 s | 0.79 / 0.93 s |
| Speed Index | 4.13 / 2.61 s | 0.57 / 0.70 s |
| TBT | 0 / 14 ms | 0 / 0 ms |
| CLS | 0.083 / 0.000 | 0.052 / 0.053 |

PageSpeed used managed Lighthouse 13.6.0 and the local run used isolated Lighthouse 13.0.0 with third-party requests blocked. The comparison shows different lab observations, with faster mobile LCP and slower mobile Speed Index in PageSpeed. The different environments prevent attributing those differences to a site change. Both sources flagged the robots file, so serving valid plain-text `/robots.txt` remains a priority.

Grant accepted Phase 2 at `dd9ca8b5025f69043cacb8c9537b4481feb4b8e2` and confirmed deletion of both temporary API keys. Saved reports and attempt markers remain in ignored local storage.

## Local Lighthouse workflow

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

## BrushBeats bounded trial acceptance — December 6, 2026

The approved trial completed at approximately 05:26 EST using Lighthouse 13.0.0. The mobile and desktop runs each used a fresh credential-free Chromium profile and received HTTP 200 for the exact approved homepage. Before launch, Docker inspection confirmed non-root containers, read-only root filesystems, dropped Linux capabilities, no new privileges, no published ports, and only the expected mounts. The browser had no default route or uplink, and gateway probes rejected unapproved origins, plaintext HTTP and loopback targets. The runner repeated the network preflight before opening the homepage. Chromium's native sandbox was disabled as approved. Both containers and networks were removed after the trial. Raw reports and sanitized JSON are in ignored local storage. The one-run-per-device allowance is spent.

| Lighthouse result | Mobile | Desktop |
| --- | ---: | ---: |
| Performance | 88 | 98 |
| Accessibility | 100 | 100 |
| Best practices | 96 | 96 |
| SEO | 91 | 91 |
| First Contentful Paint | 2.61 s | 0.70 s |
| Largest Contentful Paint | 3.39 s | 0.93 s |
| Speed Index | 2.61 s | 0.70 s |
| Total Blocking Time | 14 ms | 0 ms |
| Cumulative Layout Shift | 0.000 | 0.053 |
| Main-document server response | 112 ms | 142 ms |

Mobile trailed desktop by 10 performance points and painted its largest visible content about 2.46 seconds later under its simulated profile. Lighthouse identified paragraph text as the mobile LCP element and a heading on desktop. Only desktop recorded measurable layout shift. Accessibility scores cover automated checks only. These are single-run lab results, with no field INP measurement.

### Developer prompts

1. **Serve a valid `/robots.txt`.** Both audits reported 16 parsing errors, with HTML present in the response. Serve a dedicated plain-text file ahead of the SPA fallback. Preserve the intended crawl policy and verify the route returns that file and parses cleanly.
2. **Prioritize the mobile first paint.** Trace the first-party blocking stylesheet and the above-the-fold paragraph that became the mobile LCP element. Reduce CSS needed before first paint and defer styles that the initial viewport does not use. Lighthouse identified approximately 21 kB of unused CSS and 78 kB of unused JavaScript in both runs. Review bundle coverage, split route-only features, and verify the initial layout and interactions on mobile before comparing lab timings.
3. **Handle unavailable dependencies.** Check font fallback metrics and reserve space for content that depends on the backend response. Exercise the landing page with mocked font, backend and telemetry failures in development, then verify that the page stays readable and avoids avoidable shifts or errors in affected interactions.
4. **Check the first-party source map reference.** Both runs flagged the landing-page bundle. Verify that release tooling emits a valid map where intended or removes the stale reference if maps are kept private.

### Effects of the origin restriction

Each run blocked a Google Fonts stylesheet, a Cloudflare telemetry script and a request to the separate BrushBeats backend origin. All three console resource-load errors per run matched the blocked tunnel requests, which affected the Best practices score. The blocked font stylesheet also appeared in the render-blocking insight, so its modeled savings cannot be attributed entirely to first-party code. Fallback fonts and missing backend content can affect which element is largest, paint timing, desktop layout shift and the UI states covered by accessibility checks. Excluding telemetry also leaves its network and script cost outside this measurement. The same-origin robots response remains an actionable finding in this trial.

| Source | Role and limits |
| --- | --- |
| Local Lighthouse | First proposed lab implementation. Audit performance, automated accessibility, SEO and best practices with a pinned version and separate device profiles. Tool scores are diagnostic, and manual accessibility verification remains necessary. |
| PageSpeed Insights v5 | Optional managed lab baseline for separately approved public URLs. Confirm credential restrictions and project quota before enabling automated use. Google plans to discontinue its embedded CrUX field data. Keep URL and credentials out of logs. |
| CrUX API | Preferred field source. Requires a restricted API key, currently 150 queries/minute per project without charge. Ask for URL-level PHONE and DESKTOP records separately with P75 LCP, INP and CLS and the collection period. Leave insufficient URL coverage unavailable. Origin-level evidence requires separate authorization and explicit labeling. |
| Chrome DevTools MCP | Optional developer diagnostics in a separate browser context. No browser attachment to authenticated sessions or native application credentials. Keep it outside the app runtime and review diagnostic telemetry opt-outs. |

[PageSpeed Insights requirements](https://developers.google.com/speed/docs/insights/v5/get-started) · [CrUX API](https://developer.chrome.com/docs/crux/api) · [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp)
