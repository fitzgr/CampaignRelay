# Website Health · isolated Lighthouse workflow

This workflow prepares laboratory audits separately from field measurements. The new CLI only reads a saved Lighthouse JSON artifact. It makes no network requests, checks the exact approved requested and final URLs and device, and outputs only allowlisted scores, findings and developer prompts. It refuses arbitrary lab report titles, raw traces, screenshots and payloads. Missing field evidence remains unavailable.

## Run a loopback fixture audit

1. In a fresh command shell or isolated workstation with no application credentials and no signed-in Chrome session, pin an approved official Lighthouse CLI version locally and use its fresh Chrome profile. The procedure does not need Docker. Stop any shared remote-debugging browser attachment. Disable Lighthouse error reporting and Chrome background networking. Deny external egress for the fixture. Do not use browser cookies or API keys. [Lighthouse CLI](https://github.com/GoogleChrome/lighthouse#using-the-node-cli)
2. Place a simple static synthetic page called `fixture.html` in an isolated fixture directory. Use inline styles and no external scripts or images. Serve only that directory on loopback with `python -m http.server 8098 --bind 127.0.0.1 --directory <fixture-directory>`. Use a clean Chrome process for each run. From the isolated shell, use the locally pinned executable:

   ```powershell
   $fixtureUrl = 'http://127.0.0.1:8098/fixture.html'
   lighthouse $fixtureUrl --chrome-flags='--headless --disable-background-networking' --no-enable-error-reporting --output=json --output-path=.tokens/mobile-lab.json
   lighthouse $fixtureUrl --preset=desktop --chrome-flags='--headless --disable-background-networking' --no-enable-error-reporting --output=json --output-path=.tokens/desktop-lab.json
   python scripts/review_lighthouse.py .tokens/mobile-lab.json --url $fixtureUrl --device mobile --local-fixture
   python scripts/review_lighthouse.py .tokens/desktop-lab.json --url $fixtureUrl --device desktop --local-fixture
   ```
3. Compare the lab findings and manual acceptance steps within the same version and device profile. Stop the server and Chrome processes. Keep raw artifacts in ignored local storage and delete them under the applicable retention policy. Do not publish private page content or traces.

The handoff maps known failures to a fix and verification. An unlabeled input calls for a visible, associated label and keyboard/screen-reader verification. Layout shift calls for reserved media dimensions and a repeat run with the same profile. High Total Blocking Time calls for investigation of long tasks and script scheduling. It does not measure real-user INP.

## Separate approval for a public URL

Ask the owner to confirm one exact public HTTPS page, device profiles, authorization window and maximum of one mobile and one desktop lab run. Exclude authenticated previews, credentials, tracking/query parameters, redirects to other origins and private-network targets. Before any live run, use an isolated browser with no shared profile or secrets and enforce egress through an allowlisted network boundary that checks all origins, redirects, resolved IP addresses and subresources. Reviewer checks on the final JSON do not replace network containment. No public URL audit has been run.

| Source | Role and limits |
| --- | --- |
| Local Lighthouse | First proposed lab implementation. Audit performance, automated accessibility, SEO and best practices with a pinned version and separate device profiles. Tool scores are diagnostic, and manual accessibility verification remains necessary. |
| PageSpeed Insights v5 | Optional managed lab baseline for separately approved public URLs. Confirm credential restrictions and project quota before enabling automated use. Google plans to discontinue its embedded CrUX field data. Keep URL and credentials out of logs. |
| CrUX API | Preferred field source. Requires a restricted API key, currently 150 queries/minute per project without charge. Ask for URL-level PHONE and DESKTOP records separately with P75 LCP, INP and CLS and the collection period. Leave insufficient URL coverage unavailable. Origin-level evidence requires separate authorization and explicit labeling. |
| Chrome DevTools MCP | Optional developer diagnostics in a separate browser context. No browser attachment to authenticated sessions or native application credentials. Keep it outside the app runtime and review diagnostic telemetry opt-outs. |

[PageSpeed Insights requirements](https://developers.google.com/speed/docs/insights/v5/get-started) · [CrUX API](https://developer.chrome.com/docs/crux/api) · [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp)
