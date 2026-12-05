# Deployment and build verification

## Build identification

Every application page shows its source and the build identity of the component that served it. The deployment channel is distinct from the application environment. An expanded **Full SHA** field can be selected and copied. The short SHA points to the exact GitHub commit.

- Build static assets with `python scripts/build_site.py local`, then serve `dist` with `python -m http.server 8092 --bind 127.0.0.1 --directory dist`. A local build identifies its Git base and marks a dirty checkout. The local FastAPI process captures its own identity at first use. Restart it and regenerate the frontend after checking out a different revision.
- The generator checks hosted inputs against the checked-out SHA and requires a clean tree. It never queries the latest remote HEAD. A missing or mismatched input gives UNKNOWN. The live-readiness contract requires build artifacts with verified commit identifiers.
- The generated `build.json` and `history.html` ship with the frontend. `/api/build` returns independently loaded frontend and backend objects and no provider or identity configuration. On the pilot, both identities appear on its pages. Today the frontend and backend are built from the same checked-out revision and can display the same SHA.
- Development history contains the recent commits reachable from the build and the versions in the changelog. Production history uses `releases.json` as the approved release ledger. A development commit does not create a production release entry.

## Cloudflare Pages development project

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
| Region and service | `us-central1`, `campaignrelay-dev-pilot`; confirm project and region before provisioning |
| Compute | Request-based billing, 1 vCPU, 512 MiB, zero minimum instances, one maximum instance, Cloud Run concurrency 8 and timeout 50 seconds |
| Runtime | `CAMPAIGNRELAY_RUNTIME=pilot`, `CAMPAIGNRELAY_GA4_MODE=fixture` |
| Authentication | Direct IAP, no anonymous invokers; `CAMPAIGNRELAY_IAP_AUDIENCE` is the exact signed audience and `CAMPAIGNRELAY_IAP_SUBJECT` is the verified immutable subject |
| Probes | `/ready` startup checks config and packaged identity; `/health` liveness; neither queries GA4 |
| Requests | GET/HEAD only for the pilot. Up to 20 report requests per minute and two concurrent reports per instance. GA4 calls have 10-second RPC deadlines with client retries disabled. |
| Storage | No database, browser credentials, analytics export or raw results retained. Audit logs record fixed categories and status. Proposed log retention is 30 days. |

IAP assertions are signature-checked against Google's rotating public keys and checked for service audience, issuer, subject, issue time, expiry and the configured revocation cutoff. The authorized subject maps to the server's only tenant, application and environment binding. No local Basic credential is accepted in pilot mode. For revocation, remove IAP access, remove or replace the app's allowed subject and roll out the new revision exclusively. The cutoff rejects previously issued assertions. IAP login and reauthentication policy remain at the identity layer. [IAP signed headers](https://docs.cloud.google.com/iap/docs/signed-headers-howto) · [Direct IAP setup](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run)

### 1. Prepare PowerShell and the approved project

These steps are for **PowerShell 7 on Windows** with Git, Python 3.11+, the Google Cloud CLI and Docker running Linux containers. A project, billing account, region, and pilot invitee require approval before running the provisioning steps. Run each block in the same session. Use a dedicated project and an explicitly approved billing account.

```powershell
$PilotProject = '<approved-globally-unique-project-id>'
$PilotBilling = '<approved-billing-account-id>'
$PilotRegion = 'us-central1'
$PilotService = 'campaignrelay-dev-pilot'
$PilotRepository = 'campaignrelay'
$PilotRuntimeName = 'campaignrelay-pilot'
$PilotRuntime = "$PilotRuntimeName@$PilotProject.iam.gserviceaccount.com"
$PilotDeployer = 'user:<approved-deployer-email>'
$PilotInvitee = 'user:<approved-pilot-email>'
$PilotSubject = '<verified-immutable-IAP-subject>'

function Invoke-PilotCloud {
    & gcloud.cmd @args
    if ($LASTEXITCODE -ne 0) { throw 'gcloud failed. Resolve the error before continuing.' }
}

Invoke-PilotCloud auth login
Invoke-PilotCloud projects create $PilotProject '--name=CampaignRelay DEV Pilot'
# Supply --folder or --organization if required by your organization.
# Run the next command only after explicit billing approval.
Invoke-PilotCloud billing projects link $PilotProject "--billing-account=$PilotBilling"
Invoke-PilotCloud billing projects describe $PilotProject
$PilotProjectNumber = (Invoke-PilotCloud projects describe $PilotProject '--format=value(projectNumber)').Trim()
```

The project creator needs Project Creator on the parent. Linking billing requires the Billing Account User and project billing assignment permissions. If using an existing approved project, verify the project and billing relationship and skip creation and linking. Billing linkage is required for the pilot even if usage falls within a free tier. Verify `billingEnabled` before proceeding. In Cloud Billing, create a small project-scoped budget with alert thresholds before sending traffic. [Project creation](https://docs.cloud.google.com/resource-manager/docs/creating-managing-projects) · [Billing setup and permissions](https://docs.cloud.google.com/billing/docs/how-to/modify-project)

### 2. Enable APIs, create the registry and assign service identities

An administrator runs these commands. The initial fixture service needs no GA4 permissions, service-account key, provider environment variables, or Google Ads API.

```powershell
Invoke-PilotCloud services enable run.googleapis.com artifactregistry.googleapis.com iap.googleapis.com logging.googleapis.com iam.googleapis.com "--project=$PilotProject"
Invoke-PilotCloud artifacts repositories create $PilotRepository '--repository-format=docker' "--location=$PilotRegion" "--project=$PilotProject"
Invoke-PilotCloud iam service-accounts create $PilotRuntimeName '--display-name=CampaignRelay synthetic pilot' "--project=$PilotProject"
Invoke-PilotCloud artifacts repositories add-iam-policy-binding $PilotRepository "--location=$PilotRegion" "--project=$PilotProject" "--member=$PilotDeployer" '--role=roles/artifactregistry.writer'
Invoke-PilotCloud projects add-iam-policy-binding $PilotProject "--member=$PilotDeployer" '--role=roles/run.developer'
Invoke-PilotCloud iam service-accounts add-iam-policy-binding $PilotRuntime "--project=$PilotProject" "--member=$PilotDeployer" '--role=roles/iam.serviceAccountUser'
```

Artifact Registry Writer covers the same person's push and read access. With separate build and deploy principals, use Writer only for the builder and grant the deployer Reader instead. The project-scoped Run Developer grant permits initial service creation. Use a service-scoped grant for subsequent deployments where practical. Keep IAM policy changes with the administrator and use the dedicated runtime account for Cloud Run. Do not grant the runtime account the deployer's roles. [Cloud Run IAM](https://docs.cloud.google.com/run/docs/reference/iam/roles) · [Artifact Registry](https://docs.cloud.google.com/artifact-registry/docs/docker/names)

### 3. Build and publish an immutable image

Start in the CampaignRelay repository root at the approved, clean `develop` checkout. Verify the SHA matches the approved tested revision. The build command rejects dirty or mismatched source.

```powershell
$env:CAMPAIGNRELAY_BUILD_BRANCH = (git branch --show-current).Trim()
$env:CAMPAIGNRELAY_BUILD_SHA = (git rev-parse HEAD).Trim()
python scripts/build_site.py pilot --require-verified
if ($LASTEXITCODE -ne 0) { throw 'Build provenance verification failed.' }
$PilotRegistry = "$PilotRegion-docker.pkg.dev"
$PilotImage = "$PilotRegistry/$PilotProject/$PilotRepository/campaignrelay"
$PilotTag = "${PilotImage}:$env:CAMPAIGNRELAY_BUILD_SHA"
Invoke-PilotCloud auth configure-docker $PilotRegistry
docker build --platform linux/amd64 --tag $PilotTag .
if ($LASTEXITCODE -ne 0) { throw 'Container build failed.' }
docker push $PilotTag
if ($LASTEXITCODE -ne 0) { throw 'Image push failed.' }
$PilotDigest = (Invoke-PilotCloud artifacts docker images describe $PilotTag "--project=$PilotProject" '--format=value(image_summary.digest)').Trim()
if ($PilotDigest -notmatch '^sha256:[0-9a-f]{64}$') { throw 'Expected an image digest from Artifact Registry.' }
$PilotImageDigest = "$PilotImage@$PilotDigest"
```

### 4. Deploy privately and enable direct IAP

Ask the identity administrator to verify the invitee's immutable IAP subject using approved identity tooling. Do not substitute an email or copy an assertion into the runbook. Deploy the first revision with IAM required. For projects that need the initial OAuth client configured in the console, complete that IAP setup after the private service exists.

```powershell
$PilotAudience = "/projects/$PilotProjectNumber/locations/$PilotRegion/services/$PilotService"
$PilotSettings = "CAMPAIGNRELAY_RUNTIME=pilot,CAMPAIGNRELAY_GA4_MODE=fixture,CAMPAIGNRELAY_IAP_AUDIENCE=$PilotAudience,CAMPAIGNRELAY_IAP_SUBJECT=$PilotSubject"
$PilotDeployArgs = @(
    'run', 'deploy', $PilotService, "--project=$PilotProject", "--region=$PilotRegion"
    "--image=$PilotImageDigest", "--service-account=$PilotRuntime"
    '--no-allow-unauthenticated', '--cpu=1', '--memory=512Mi', '--cpu-throttling'
    '--min-instances=0', '--max-instances=1', '--concurrency=8', '--timeout=50s'
    '--startup-probe=httpGet.path=/ready,httpGet.port=8080,periodSeconds=5,failureThreshold=12'
    '--liveness-probe=httpGet.path=/health,httpGet.port=8080,periodSeconds=30'
    "--set-env-vars=$PilotSettings"
)
Invoke-PilotCloud @PilotDeployArgs
```

An administrator enables **Identity-Aware Proxy (IAP)** directly on the service from **Cloud Run > Security**, following the OAuth setup for the project's organization and invitee type. Verify that Cloud Run Invoker is granted to the IAP service agent and remove any unintended direct invokers. The invitee gets IAP access, not direct Cloud Run Invoker. After IAP is enabled, grant the invite and capture the service URL.

```powershell
$PilotIapAgent = "serviceAccount:service-$PilotProjectNumber@gcp-sa-iap.iam.gserviceaccount.com"
Invoke-PilotCloud run services add-iam-policy-binding $PilotService "--project=$PilotProject" "--region=$PilotRegion" "--member=$PilotIapAgent" '--role=roles/run.invoker'
Invoke-PilotCloud iap web add-iam-policy-binding '--resource-type=cloud-run' "--service=$PilotService" "--project=$PilotProject" "--region=$PilotRegion" "--member=$PilotInvitee" '--role=roles/iap.httpsResourceAccessor'
$PilotUrl = (Invoke-PilotCloud run services describe $PilotService "--project=$PilotProject" "--region=$PilotRegion" '--format=value(status.url)').Trim()
Invoke-PilotCloud run services get-iam-policy $PilotService "--project=$PilotProject" "--region=$PilotRegion"
```

When updating an existing protected service, keep IAP enabled and verify the active traffic revision. [Direct IAP and OAuth setup](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run) · [Cloud Run health checks](https://docs.cloud.google.com/run/docs/configuring/healthchecks)

### 5. Verify security before using the pilot

1. In a signed-out browser, open `$PilotUrl/analytics` and the analytics API. Expect IAP sign-in or denial and no analytics payload. An uninvited identity must receive a denial.
2. As the invited identity, check `/health`, `/ready`, `/api/build`, `/analytics` and `/demo/` on the pilot origin. Verify both components report the approved SHA. The report should say **DEMO DATA**, and the GA4 connection endpoint should say **DISCONNECTED**.
3. As that same identity, request `/api/analytics/brushbeats/production/report`, `/api/analytics/other/development/report`, and the authorized development route with `?property_id=999&stream_id=999`. Expect HTTP 403 before provider access. Confirm there is no permissive cross-origin access.
4. Test revocation by removing the IAP invite and, if necessary, replacing the allowed subject and shifting all traffic to that revision. A revoked identity must regain neither browser nor API access. Remove any traffic tags that still expose an old authorization configuration. Reinvite only after the test and when approved.
5. Check redacted application logs. In Logging, configure a filter to exclude request logs containing full URLs from the pilot's retained destination, and confirm the proposed 30-day audit retention. Keep revision, digest, Git SHA, outcomes and cost observations in the pilot record.

A later, separately approved live revision may use Cloud Run service identity as ADC. Enable the IAM Credentials and Analytics Data APIs only when required and approved. Grant Token Creator only on the approved BrushBeats DEV impersonation target, with existing read-only access. Keep configuration server-side and keyless. The current runbook deploys the fixture revision only. [Cloud Run service identity](https://docs.cloud.google.com/run/docs/configuring/services/service-identity)

### Cost and rollback

At 10,000 requests per month, two billed seconds per request, 1 vCPU, 512 MiB, and zero idle instances, the estimate is **US$0 for Cloud Run compute and requests if the shared free tier remains available**. That model uses about 20,000 vCPU-seconds and 10,000 GiB-seconds. Carry a provisional **US$0–5 per month** planning allowance for a low-traffic test, with image storage, logs, builds and transfer measured separately. Direct IAP avoids a load balancer. Estimate excludes paid identity options and sustained traffic. A billing budget is an alert and does not cap charges. [Cloud Run pricing](https://cloud.google.com/run/pricing) · [Direct IAP cost](https://cloud.google.com/blog/products/serverless/iap-integration-with-cloud-run)

Record the container digest, build SHA and known-good fixture revision before sending traffic to a later revision. To roll back, shift 100% of traffic to the verified fixture revision:

```powershell
$PilotRollbackRevision = '<verified-fixture-revision>'
Invoke-PilotCloud run services update-traffic $PilotService "--project=$PilotProject" "--region=$PilotRegion" "--to-revisions=${PilotRollbackRevision}=100"
Invoke-PilotCloud run services describe $PilotService "--project=$PilotProject" "--region=$PilotRegion" '--format=json(status.traffic)'
```

Keep IAP enabled and confirm the active revision through `/api/build`. Never roll back to a revision whose subject allowlist would undo an access revocation.
