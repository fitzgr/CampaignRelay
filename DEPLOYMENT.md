# Deployment and build verification

## Build identification

Every application page shows its source and the build identity of the component that served it. The deployment channel is distinct from the application environment. An expanded **Full SHA** field can be selected and copied. The short SHA points to the exact GitHub commit.

- Build static assets with `python scripts/build_site.py local`, then serve `dist` with `python -m http.server 8092 --bind 127.0.0.1 --directory dist`. A local build identifies its Git base and marks a dirty checkout. The local FastAPI process captures its own identity at first use. Restart it and regenerate the frontend after checking out a different revision.
- The generator checks hosted inputs against the checked-out SHA and requires a clean tree. It never queries the latest remote HEAD. A missing or mismatched input gives UNKNOWN. The live-readiness contract requires build artifacts with verified commit identifiers.
- The generated `build.json` and `history.html` ship with the frontend. `/api/build` returns independently loaded frontend and backend objects and no provider or identity configuration. On the pilot, both identities appear on its pages. Today the frontend and backend are built from the same checked-out revision and can display the same SHA.
- Development history contains the recent commits reachable from the build and the versions in the changelog. Production history uses `releases.json` as the approved release ledger. A development commit does not create a production release entry.

## Cloudflare Pages development project

Grant approved automatic publication of tested synthetic DEV milestones to the existing free Cloudflare Pages project campaignrelay-dev (develop branch) on December 11, 2026. Use the existing Git-triggered build; do not use [CF-Pages-Skip] for an accepted synthetic milestone. Check local tests and builds, ensure no private artifacts or credentials are included, preserve the previous verified deployment revision, and verify the deployed build.json and header against the expected SHA. Record pending or failed verification explicitly. Intermediate or unaccepted changes may still use the skip flag. No extra spending, account settings changes, production promotion, private hosted deployment, provider access, or private evidence publication is authorized by this policy.

The public DEV build observed immediately before the first authorized update was v0.9.0-dev at `0dc168ecd204cbb0491e114fa1b190b11536a98d`. Retain this as the prior observed rollback reference. The new revision is not verified until the public metadata matches.

In **Workers & Pages > campaignrelay-dev > Settings > Build**, keep the repository root and the existing `develop` branch binding, use framework **None**, and set:

| Setting | Value |
|---|---|
| Build command | `python scripts/build_site.py cloudflare --require-verified` |
| Build output directory | `dist` |
| Build image | Version 3 with Python 3.11 or later |
| Production environment build variable (for this DEV project) | `SKIP_DEPENDENCY_INSTALL=true` (Text) |

On 2026-12-05, reconnecting only the CampaignRelay Git repository restored fresh deployments. Retrying an old deployment retains its original commit; use a fresh deployment when the branch has advanced. Automatic dependency installation caused or contributed to the strict metadata verification failure; skipping it resolved the observed failure. Keep `--require-verified` enabled. The static generator uses the standard library on the Linux build image.

Cloudflare supplies `CF_PAGES_BRANCH` and `CF_PAGES_COMMIT_SHA`. Do not override them. Redeploy the exact `develop` commit and compare `/build.json` and the header with the deployment record. The previous `exit 0` / `docs` build can serve the synthetic site with an UNKNOWN build header. It does not generate the history page. The history depth is limited to the Git history Cloudflare checked out. [Cloudflare build settings](https://developers.cloudflare.com/pages/configuration/build-configuration/) · [Build images](https://developers.cloudflare.com/pages/configuration/build-image/)

After each development push, compare the remote `develop` SHA with the public `/build.json` and the visible header's linked commit. Require all three to agree, along with the DEV channel and `develop` branch. After allowing the automatic build to finish, treat a missing or mismatched SHA as a deployment verification failure, regardless of HTTP 200. Capture the expected and observed revisions. An old deployment retry does not establish verification for a newer SHA.

## GitHub Pages production

Production has migrated to **GitHub Actions**, with `CAMPAIGNRELAY_PAGES_ACTIONS=enabled`. Approved pushes to `main` trigger **Production Pages**. The workflow compares `GITHUB_SHA` to the exact checkout and deploys only the generated `dist` artifact. Verify the workflow SHA, public header and `/CampaignRelay/build.json` before recording a release. [GitHub Pages workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

## Cloud Run pilot proposal for approval

Use a separate development Google Cloud project, direct Cloud Run IAP and an invite for one BrushBeats tenant member. The initial revision runs in fixture mode, serving the synthetic frontend and analytics interface from the same HTTPS origin. It uses a dedicated runtime service account with no GA4 permissions. Keep the public GitHub Pages and Cloudflare Pages apps synthetic. The local backend stays on loopback.

| Setting | Proposed value |
|---|---|
| Project, region and service | Existing project `campaignrelay-dev-pilot` (project number `917790370072`, no organization), proposed service `campaignrelay-dev-pilot` in `northamerica-northeast2` (Toronto) |
| Other resources | Existing regional Docker repository and keyless runtime account. The service, IAP binding, OAuth setup and single invite are pending. |
| Compute | Request-based billing, 1 vCPU, 512 MiB, zero minimum instances, one maximum instance, Cloud Run concurrency 8 and timeout 50 seconds |
| Runtime | `CAMPAIGNRELAY_RUNTIME=pilot`, `CAMPAIGNRELAY_GA4_MODE=fixture` |
| Authentication | Direct IAP, no anonymous invokers; `CAMPAIGNRELAY_IAP_AUDIENCE` is the exact signed audience and `CAMPAIGNRELAY_IAP_SUBJECT` is the verified immutable subject |
| Probes | `/ready` startup checks config and packaged identity; `/health` liveness; neither queries GA4 |
| Requests | GET/HEAD only for the pilot. Up to 20 report requests per minute and two concurrent reports per instance. GA4 calls have 10-second RPC deadlines with client retries disabled. |
| Storage | No database, browser credentials, analytics export or raw results retained. Audit logs record fixed categories and status. Proposed log retention is 30 days. |

IAP assertions are signature-checked against Google's rotating public keys and checked for service audience, issuer, subject, issue time, expiry and the configured revocation cutoff. The authorized subject maps to the server's only tenant, application and environment binding. No local Basic credential is accepted in pilot mode. For revocation, remove IAP access, remove or replace the app's allowed subject and roll out the new revision exclusively. The cutoff rejects previously issued assertions. IAP login and reauthentication policy remain at the identity layer. [IAP signed headers](https://docs.cloud.google.com/iap/docs/signed-headers-howto) · [Direct IAP setup](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run)

### Stage C preflight, 2026-12-05

| Component | Status |
|---|---|
| Project and billing | Independently verified active dedicated project, no organization parent, and an open linked **CAD** billing account. |
| Monthly controls | Manually verified in Google Cloud Console on December 5, 2026. Both controls are scoped to the pilot project. The C$7.10 monthly project budget alerts at 50%, 90%, and 100%. The C$7.10 monthly Cloud Run cap showed **Configured**, has notifications at 50%, 80%, and 100%, and resets automatically at the beginning of each month. The Console reported C$0.00 in expenditure. Earlier settings showed billing administrators and project owners as recipients. The final summary did not show recipients. API verification was unavailable. |
| APIs | Verified `run.googleapis.com`, `artifactregistry.googleapis.com`, `iap.googleapis.com`, `iam.googleapis.com` and `logging.googleapis.com` enabled. IAM Credentials was already enabled. Analytics Data, Analytics Admin, Google Ads and the Cloud CLI Execution MCP API were absent from the enabled list. No APIs were changed. |
| Registry | Independently verified empty Standard Docker repository `campaignrelay` in Toronto, description `CampaignRelay DEV container images`, Google-managed encryption, labels `application=campaignrelay` and `environment=dev`, mutable tags, cleanup dry run, and disabled automatic scanning. The operator reported platform logs as default disabled. No explicit repository or regional project logging override surfaced. |
| Identity and permissions | Verified the dedicated runtime account exists, has no user-managed keys and no direct project roles. The deployment operator already has project Owner. Tested service create/get/update/IAM, IAP policy and OAuth client create/update, registry upload/download/get, and runtime `actAs` all succeeded. No additional operator grants are proposed. Leave the default compute account and BrushBeats configuration in place. |
| Pending | No Cloud Run service or image exists. Docker Desktop is now verified locally. The approved image passed its local smoke tests. The service-level IAP agent invoker binding, external OAuth and the single invite remain to be configured for the new service. |

In **Billing > Budgets & alerts**, confirm the alert budget covers only this project and the enforcement budget is scoped to this project and Cloud Run. Check the amount, thresholds, recipient options and cap state. Do not enable the Budget API just to verify settings. **Stop before registry upload, Cloud Run deployment, IAP/OAuth or IAM changes until fixture deployment is explicitly approved.** Hosted GA4 and Google Ads remain out of scope.

### 1. Verify the local Docker prerequisite

Windows build 26300, WSL 2.7.12 with working x86_64 Ubuntu WSL2, an active hypervisor, approximately 31 GiB RAM and the Windows Server service running automatically were observed. Windows Update and component-servicing reboot flags were clear. Docker Desktop 4.101.0 and Engine 29.10.1 were subsequently verified in the `desktop-linux` context. If an existing PowerShell session predates a per-user installation, reopen it or prepend the installed `DockerDesktop\resources\bin` directory to that shell's PATH. The credential helper must be on PATH for public image pulls and registry authentication. Personal development qualifies for the free terms.

```powershell
wsl.exe --list --verbose
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

Continue when the server responds and reports Linux with x86_64 or amd64. [Windows installation](https://docs.docker.com/desktop/setup/install/windows-install/) · [Docker Desktop license](https://docs.docker.com/subscription-billing/desktop-license)

### 2. Verify the invitee's immutable subject locally

Use PowerShell 7 from the repository root with development dependencies installed. Enter the invite email and approved Git SHA privately. This workflow successfully verified the Google token locally without printing or storing the token or subject.

```powershell
$PilotProject = 'campaignrelay-dev-pilot'
$PilotProjectNumber = '917790370072'
$PilotRegion = 'northamerica-northeast2'
$PilotService = 'campaignrelay-dev-pilot'
$PilotRepository = 'campaignrelay'
$PilotRuntime = "campaignrelay-pilot@$PilotProject.iam.gserviceaccount.com"
$PilotEmail = Read-Host 'Enter the single approved Google account email'
$PilotApprovedSha = Read-Host 'Enter the approved develop commit SHA'

function Invoke-PilotCloud {
    & gcloud.cmd @args
    if ($LASTEXITCODE -ne 0) { throw 'gcloud failed. Resolve the error before continuing.' }
}

$PilotActive = (Invoke-PilotCloud auth list '--filter=status:ACTIVE' '--format=value(account)').Trim()
if ($PilotEmail -ne $PilotActive) { throw 'Expected the approved invitee as the active gcloud identity.' }
$VerifySubject = @'
import json, re, sys
from urllib.request import urlopen
from google.auth import jwt
try:
    with urlopen("https://www.googleapis.com/oauth2/v1/certs", timeout=8) as response:
        certs = json.load(response)
    claims = jwt.decode(sys.stdin.read().strip(), certs=certs, audience=sys.argv[1])
except Exception:
    raise SystemExit("Google identity token verification failed") from None
if claims.get("iss") not in {"https://accounts.google.com", "accounts.google.com"}:
    raise SystemExit("Unexpected Google issuer")
if claims.get("email_verified") is not True or claims.get("email", "").lower() != sys.argv[2].lower():
    raise SystemExit("The invited email did not match the verified account")
subject = claims.get("sub", "")
if not re.fullmatch(r"[0-9]{1,160}", subject):
    raise SystemExit("Unexpected Google account subject")
print(subject)
'@
$PilotSubjectNumber = gcloud.cmd auth print-identity-token "--account=$PilotEmail" --quiet |
    python -c $VerifySubject '32555940559.apps.googleusercontent.com' $PilotEmail
if ($LASTEXITCODE -ne 0 -or $PilotSubjectNumber -notmatch '^[0-9]{1,160}$') {
    throw 'Unable to verify the invited subject.'
}
$PilotSubject = "accounts.google.com:$PilotSubjectNumber"
Remove-Variable PilotSubjectNumber
$PilotAudience = "/projects/$PilotProjectNumber/locations/$PilotRegion/services/$PilotService"
```

The verifier checks Google's signature, expiry, issuer, the installed Cloud SDK OAuth audience, and the verified invite email. IAP represents the immutable Google subject with the `accounts.google.com:` prefix. The local token is never reused as an IAP assertion. The deployed app still requires the actual signed IAP assertion for its Cloud Run audience. Do not bypass that check or use an email or wildcard subject in the app. [Google OpenID claims](https://developers.google.com/identity/openid-connect/openid-connect) · [IAP token claims](https://docs.cloud.google.com/docs/authentication/token-types)

### 3. Build and smoke-test locally

```powershell
$env:CAMPAIGNRELAY_BUILD_BRANCH = (git branch --show-current).Trim()
$env:CAMPAIGNRELAY_BUILD_SHA = (git rev-parse HEAD).Trim()
if ($env:CAMPAIGNRELAY_BUILD_BRANCH -ne 'develop' -or $env:CAMPAIGNRELAY_BUILD_SHA -ne $PilotApprovedSha) {
    throw 'Checkout does not match the approved develop revision.'
}
python scripts/build_site.py pilot --require-verified
if ($LASTEXITCODE -ne 0) { throw 'Build provenance verification failed.' }
$PilotLocalTag = "campaignrelay-pilot:${env:CAMPAIGNRELAY_BUILD_SHA}"
docker build --pull --no-cache --platform linux/amd64 --tag $PilotLocalTag .
if ($LASTEXITCODE -ne 0) { throw 'Container build failed.' }
docker run --rm --detach --name campaignrelay-local -p 127.0.0.1:8087:8080 -e "CAMPAIGNRELAY_IAP_AUDIENCE=$PilotAudience" -e 'CAMPAIGNRELAY_IAP_SUBJECT=accounts.google.com:123' $PilotLocalTag
```

Check `http://127.0.0.1:8087/health`, `/ready` and `/api/build` for fixture mode, readiness and the exact frontend and backend SHA. Expect HTTP 401 at `/analytics` without an assertion. Stop with `docker stop campaignrelay-local`.

Before any upload, scan the exact local AMD64 image. Use a new scan directory for each candidate so Trivy downloads the current database. Keep the reports and SBOM with the exact Git SHA and local image ID. The public database download needs no Google Cloud access. [Trivy image scan](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/)

```powershell
$Scan = (New-Item -ItemType Directory -Path "dist/security/$env:CAMPAIGNRELAY_BUILD_SHA").FullName
$Trivy = 'ghcr.io/aquasecurity/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36'
$Mount = "type=bind,src=$Scan,dst=/scan"
docker save --output "$Scan/image.tar" $PilotLocalTag
if ($LASTEXITCODE) { throw 'Image export failed' }
docker run --rm --cap-drop ALL --security-opt no-new-privileges --mount $Mount $Trivy --cache-dir /scan/cache image --input /scan/image.tar --scanners vuln --format json --output /scan/vulnerabilities.json --timeout 10m
if ($LASTEXITCODE) { throw 'Vulnerability scan failed' }
docker run --rm --cap-drop ALL --security-opt no-new-privileges --mount $Mount $Trivy --cache-dir /scan/cache image --input /scan/image.tar --format cyclonedx --output /scan/sbom.cdx.json --timeout 10m
if ($LASTEXITCODE) { throw 'SBOM generation failed' }
docker run --rm --mount $Mount $Trivy --cache-dir /scan/cache --version
docker image inspect $PilotLocalTag --format '{{.Os}}/{{.Architecture}} {{.Id}}'
python scripts/review_container_scan.py "$Scan/vulnerabilities.json"
if ($LASTEXITCODE) { throw 'Container vulnerability gate failed' }
```

The gate fails for any critical finding or any high finding with a published fix in the database. Review every remaining high, including whether the affected component is used and how it can receive untrusted input. Document the review and obtain explicit approval for the exact replacement image before upload. The develop CI container job uses the same gate with a read-only repository token. It uses no Google Cloud credentials or paid Artifact Analysis scanning.

For maintenance, review new [official Python base manifests](https://hub.docker.com/_/python), Debian security updates and Python advisories. Update the pinned base digest in the Dockerfile after verifying the AMD64 variant. The Dockerfile installs current signed Debian updates on each clean build, so OS packages can advance even while the base digest stays fixed. After changing dependencies or the Python minor version, resolve from `pyproject.toml` in the pinned Linux AMD64 base with `python -m pip install --dry-run --ignore-installed --only-binary=:all: --report /tmp/pilot-resolve.json .` on a writable checkout copy. For each dependency, write its resolved name, exact version and wheel SHA-256 from `download_info.archive_info.hashes.sha256` to `requirements-pilot.txt`. Exclude the local CampaignRelay build. Rebuild, test and scan before publishing the candidate. Review scanner updates and pin their image digest in CI and here together.

### 4. After approval, upload and deploy by immutable digest

Only run after approval for both upload and the fixture deployment. No GitHub Actions cloud permissions are needed.

For approval tied to an existing local image, verify the image ID, architecture, embedded frontend and backend SHA, and fresh Trivy report before uploading. Use the already reviewed local tag. Skip the rebuild commands in step 3 for that candidate.

```powershell
$PilotRegistry = "$PilotRegion-docker.pkg.dev"
$PilotImage = "$PilotRegistry/$PilotProject/$PilotRepository/campaignrelay"
$PilotTag = "${PilotImage}:$env:CAMPAIGNRELAY_BUILD_SHA"
Invoke-PilotCloud auth configure-docker $PilotRegistry
docker tag $PilotLocalTag $PilotTag
if ($LASTEXITCODE -ne 0) { throw 'Tagging the local image failed.' }
$PilotPush = docker push $PilotTag
if ($LASTEXITCODE -ne 0) { throw 'Image push failed.' }
$PilotUploadedDigest = [regex]::Match(($PilotPush -join "`n"), 'digest:\s*(sha256:[0-9a-f]{64})').Groups[1].Value
$PilotDigest = (Invoke-PilotCloud artifacts docker images describe $PilotTag "--project=$PilotProject" '--format=value(image_summary.digest)').Trim()
if ($PilotDigest -notmatch '^sha256:[0-9a-f]{64}$' -or $PilotDigest -ne $PilotUploadedDigest) {
    throw 'Registry digest did not match the uploaded image.'
}
$PilotImageDigest = "$PilotImage@$PilotDigest"
```

#### Deploy privately and enable direct IAP

Deploy the first fixture revision with IAM required. Keep the audience and verified subject from step 2.

```powershell
$PilotSettings = "CAMPAIGNRELAY_RUNTIME=pilot,CAMPAIGNRELAY_GA4_MODE=fixture,CAMPAIGNRELAY_IAP_AUDIENCE=$PilotAudience,CAMPAIGNRELAY_IAP_SUBJECT=$PilotSubject"
$PilotDeployArgs = @(
    'run', 'deploy', $PilotService, "--project=$PilotProject", "--region=$PilotRegion"
    "--image=$PilotImageDigest", "--service-account=$PilotRuntime"
    '--no-allow-unauthenticated', '--invoker-iam-check', '--cpu=1', '--memory=512Mi', '--cpu-throttling'
    '--min=0', '--max=1', '--concurrency=8', '--timeout=50s'
    '--startup-probe=httpGet.path=/ready,httpGet.port=8080,periodSeconds=5,failureThreshold=12'
    '--liveness-probe=httpGet.path=/health,httpGet.port=8080,periodSeconds=30'
    "--set-env-vars=$PilotSettings"
)
Invoke-PilotCloud @PilotDeployArgs
```

After the private service exists, configure external OAuth and direct IAP in the Console:

1. Confirm the project selector shows **CampaignRelay DEV Pilot**. Open **Google Auth Platform > Branding > Get started** if the consent screen has not been created. Use **CampaignRelay DEV Pilot** as the app name and supply the approved support and contact addresses privately.
2. Open **Google Auth Platform > Audience**, select **External**, and keep the app in **Testing** for this pilot. Under **Test users**, add only the approved invitee. This OAuth list and the IAP policy are separate controls.
3. In **Cloud Run > Services**, select **campaignrelay-dev-pilot** in Toronto. On **Security**, select **Require authentication > Identity-Aware Proxy (IAP)**. Under IAP, open **Edit policy > Configure in IAP** and use the custom OAuth setup for projects outside a Google organization. Use **Auto generate credentials** in the custom OAuth settings if offered. If creating a **Web application** OAuth client manually, use the exact redirect URI shown by IAP. Enter the secret only in Google's Console, then **Save** or use **View diff & redeploy** when prompted. Keep the invoker IAM check on and leave public access off.
4. On the service's IAP policy, verify the only invited user has **IAP-secured Web App User**. Verify the Cloud Run service policy grants **Cloud Run Invoker** to the dedicated Google-managed IAP service agent and contains no `allUsers` or `allAuthenticatedUsers` binding. Share confirmation of the setting, without screenshots that contain secrets or tokens.

[Direct IAP setup](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run) · [Custom OAuth clients](https://docs.cloud.google.com/iap/docs/custom-oauth-configuration)

IAP must have its Google-managed service agent. Check policies first and skip binding commands already completed by the Console. Grant only the IAP agent service-scoped Cloud Run Invoker and the invitee service-scoped IAP access. Do not add roles to the runtime identity.

```powershell
$PilotIapAgent = "serviceAccount:service-$PilotProjectNumber@gcp-sa-iap.iam.gserviceaccount.com"
Invoke-PilotCloud run services get-iam-policy $PilotService "--project=$PilotProject" "--region=$PilotRegion"
Invoke-PilotCloud iap web get-iam-policy '--resource-type=cloud-run' "--service=$PilotService" "--project=$PilotProject" "--region=$PilotRegion"
Invoke-PilotCloud run services add-iam-policy-binding $PilotService "--project=$PilotProject" "--region=$PilotRegion" "--member=$PilotIapAgent" '--role=roles/run.invoker'
Invoke-PilotCloud iap web add-iam-policy-binding '--resource-type=cloud-run' "--service=$PilotService" "--project=$PilotProject" "--region=$PilotRegion" "--member=user:$PilotEmail" '--role=roles/iap.httpsResourceAccessor'
$PilotUrl = (Invoke-PilotCloud run services describe $PilotService "--project=$PilotProject" "--region=$PilotRegion" '--format=value(status.url)').Trim()
Invoke-PilotCloud run services get-iam-policy $PilotService "--project=$PilotProject" "--region=$PilotRegion"
```

When updating an existing protected service, keep IAP enabled and verify the active traffic revision. [Direct IAP and OAuth setup](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run) · [Cloud Run health checks](https://docs.cloud.google.com/run/docs/configuring/healthchecks)

### 5. Verify security before using the pilot

1. In a signed-out browser, open `$PilotUrl/analytics` and the analytics API. Expect IAP sign-in or denial and no analytics payload. An uninvited identity must receive a denial.
2. As the invited identity, check `/health`, `/ready`, `/api/build`, `/analytics` and `/demo/` on the pilot origin. Verify both components report the approved SHA. The report should say **DEMO DATA**, and the GA4 connection endpoint should say **DISCONNECTED**.
3. As that same identity, request `/api/analytics/brushbeats/production/report`, `/api/analytics/other/development/report`, and the authorized development route with `?property_id=999&stream_id=999`. Expect HTTP 403 before provider access. Confirm there is no permissive cross-origin access.
4. Test revocation by removing the IAP invite and, if necessary, replacing the allowed subject and shifting all traffic to that revision. A revoked identity must regain neither browser nor API access. Remove any traffic tags that still expose an old authorization configuration. Reinvite only after the test and when approved.
5. Check redacted application logs and the 30-day retention of the pilot project's `_Default` bucket. The `campaignrelay-pilot-query-urls` exclusion drops new managed Cloud Run request logs containing a query string for this service. Its filter combines `resource.type="cloud_run_revision"`, `resource.labels.service_name="campaignrelay-dev-pilot"`, `log_id("run.googleapis.com/requests")` and `httpRequest.requestUrl =~ "[?]"`. It preserves query-free request logs, redacted application audit lines and Cloud Audit Logs. Existing retained entries expire on the original schedule. Verify the rule by sending a harmless query from an invited fixture session and checking that the app audit entry is retained without a matching platform request entry. Confirm no additional sink routes these requests to another destination. [Cloud Run logging](https://docs.cloud.google.com/run/docs/logging) · [Log routing](https://docs.cloud.google.com/logging/docs/routing/overview)

After the Console's IAP setup, verify that the Cloud Run invoker IAM check is still enabled. In the absence of Cloud Resource Manager API access, the existing IAP API can read the service policy by numeric project at `projects/PROJECT_NUMBER/iap_web/cloud_run-REGION/services/SERVICE_NAME:getIamPolicy`. Use an authenticated POST with an empty JSON object and report only counts and expected roles. [IAP policy resource paths](https://docs.cloud.google.com/iap/docs/managing-access)

For the browser pass, use the invited account to check `/api/build`, the development connection and the three authorized report windows. Record status codes for the out-of-scope URLs in step 3. Report any authenticated cross-site rejection only when the browser actually sends a cross-site request with an active session and the application returns its same-origin denial. A redirect at the proxy only verifies the edge boundary. Use a separate private browser profile for an uninvited account if available. For revocation, coordinate with the invitee to verify loss of access in their existing session and repeat the authorized checks after restoring the single invite. Never record cookies, OAuth credentials or signed request headers.

For hosted expiry verification, use the signed-in browser and Google's IAP test mode on `/analytics`. First request `?gcp-iap-mode=SECURE_TOKEN_TEST&iap-secure-token-test-type=NOT_SET` and expect the dashboard. Repeat with `PAST_EXPIRATION` and expect application HTTP 401 with “Pilot authentication required.” A response with the `X-Goog-IAP-Generated-Response` header is an edge decision and does not demonstrate application expiry rejection. Return to plain `/analytics` and confirm access. Keep test results to status and reason. [IAP assertion test mode](https://docs.cloud.google.com/iap/docs/query-parameters-and-headers-howto#testing_jwt_verification)

The December 5 exercise sent 100% of traffic to `campaignrelay-dev-pilot-00002-4l9`, rolled back to `campaignrelay-dev-pilot-00001-k7l`, then restored 100% to `campaignrelay-dev-pilot-00002-4l9`. Both images were verified independently by their registry digests. The original revision remains the rollback target. Recheck the target's runtime authorization before sending traffic to it, especially after a subject revocation. [Cloud Run revision traffic](https://docs.cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration)

A separately approved live revision would use Cloud Run service identity as ADC. The [Stage E plan](STAGE-E.md) identifies the proposed API consumers, narrowly scoped impersonation, read-only GA4 binding, cost model and rollback. The current runbook deploys fixture revisions only.

On December 5, the separately approved Stage E revision `campaignrelay-dev-pilot-stage-e-3c72b6a` was staged without a traffic tag or default traffic. The styled fixture `campaignrelay-dev-pilot-00002-4l9` remains the operational revision. Use [the Stage E smoke checklist](STAGE-E.md#implementation-and-validation) for the first authorized DEV reads only after confirming the property grant and effective access.

### Reassess the deployed image

Record the Git SHA, registry digest, active revision, scan database timestamp, accepted findings and review deadline. For reassessment, confirm the active revision and digest in Cloud Run, authenticate Docker to the existing registry, then pull by the recorded digest:

```powershell
docker pull --platform linux/amd64 $PilotImageDigest
if ($LASTEXITCODE -ne 0) { throw 'Pulling the deployed digest failed.' }
docker image inspect $PilotImageDigest --format '{{json .RepoDigests}}'
docker save --platform linux/amd64 --output "$Scan/image.tar" $PilotImageDigest
if ($LASTEXITCODE -ne 0) { throw 'Exporting the deployed image failed.' }
```

Confirm the inspected repository digest matches the recorded one. Use a fresh scan directory and the Trivy commands in step 3. Compare individual HIGH and CRITICAL advisories and packages to the accepted report and check Debian for fixes. Keep a weekly review of patch availability while the pilot is running. A weekly GitHub scan of a freshly built development image could identify future patches without cloud credentials or paid scanning, but it would not assess the private deployed digest. Retain the existing push-time gate and perform exact-digest reviews locally with the operator's existing registry access. If a fix or new severe advisory appears, prioritize a fresh release candidate, rescan it, obtain approval for its exact identity, and deploy by digest. Record the previous known-good revision before changing traffic.

### Cost and rollback

At 10,000 requests per month, two billed seconds per request, 1 vCPU and 512 MiB, the model is 20,000 vCPU-seconds and 10,000 GiB-seconds with zero minimum instances. Before free-tier discounts, the illustrative Cloud Run request, CPU and memory charges are about US$0.51 in Iowa or US$0.71 in Toronto. With sufficient shared free-tier credit, compute and request charges are expected to be US$0. The total low-traffic planning allowance remains **US$0–5/month**, about **C$0–7.11/month** at the Bank of Canada December 4, 2026 rate of 1.4213 CAD per USD. Image storage, transfer, logging and taxes vary. Direct IAP avoids a dedicated load balancer and this estimate excludes paid identity features. The project alert budget sends notifications. The separate Cloud Run cap enforces against **estimated gross Cloud Run costs before savings and credits** for all Cloud Run resource types in the selected project. It pauses new Cloud Run usage when enforced and resets automatically at the next monthly period. Reporting and enforcement latency can cause billable overages. Registry, logging, other services and ongoing fixed charges may still accrue. The instance maximum is a scaling control. [Cloud Billing spend caps](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps) · [Cloud Run enforcement](https://docs.cloud.google.com/run/docs/configuring/billing-settings) · [Cloud Run pricing](https://cloud.google.com/run/pricing) · [IAP costs](https://cloud.google.com/blog/products/serverless/iap-integration-with-cloud-run) · [Bank of Canada](https://www.bankofcanada.ca/rates/daily-digest/)

Record the container digest, build SHA and known-good fixture revision before sending traffic to a later revision. To roll back, shift 100% of traffic to the verified fixture revision:

```powershell
$PilotRollbackRevision = '<verified-fixture-revision>'
Invoke-PilotCloud run services update-traffic $PilotService "--project=$PilotProject" "--region=$PilotRegion" "--to-revisions=${PilotRollbackRevision}=100"
Invoke-PilotCloud run services describe $PilotService "--project=$PilotProject" "--region=$PilotRegion" '--format=json(status.traffic)'
```

Keep IAP enabled and confirm the active revision through `/api/build`. Never roll back to a revision whose subject allowlist would undo an access revocation.


### Shutdown

First revoke the invited IAP principal and verify signed-out and previously invited browsers cannot reach analytics. Keep the service behind IAP and review revision tags. If permanent shutdown is separately authorized, delete the Cloud Run service in the dedicated project, then inventory the registry and logging buckets and remove only resources approved for deletion. Registry storage and retention may still incur costs after the service stops. Confirm the project budget and billing disposition with the billing administrator. Keep the existing BrushBeats project and its credentials intact.

```powershell
Invoke-PilotCloud iap web remove-iam-policy-binding '--resource-type=cloud-run' "--service=$PilotService" "--project=$PilotProject" "--region=$PilotRegion" "--member=user:$PilotEmail" '--role=roles/iap.httpsResourceAccessor'
# Permanent shutdown only after separate approval:
# Invoke-PilotCloud run services delete $PilotService "--project=$PilotProject" "--region=$PilotRegion"
```
