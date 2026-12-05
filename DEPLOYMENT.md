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

### Setup after approval

1. Enable `run.googleapis.com`, `artifactregistry.googleapis.com`, `iap.googleapis.com` and `logging.googleapis.com` in the development project. Enable billing only under separate approval. Use a regional Artifact Registry Docker repository and a dedicated runtime service account. The build/push principal needs Artifact Registry Writer on that repository. The deployer needs Cloud Run Developer, Artifact Registry Reader and Service Account User on the runtime account. A separate administrator configures IAP/IAM policy. Grant only the IAP service agent Cloud Run Invoker and the invited principal the IAP-Secured Web App User role for this service. [Cloud Run IAM](https://docs.cloud.google.com/run/docs/reference/iam/roles)
2. Build from a clean, tested checkout of the approved `develop` revision. In Bash, with project-specific environment values supplied securely:

```bash
export CAMPAIGNRELAY_BUILD_BRANCH="$(git branch --show-current)"
export CAMPAIGNRELAY_BUILD_SHA="$(git rev-parse HEAD)"
python scripts/build_site.py pilot --require-verified

gcloud auth configure-docker "${REGION}-docker.pkg.dev"
docker build --platform linux/amd64 -t "${IMAGE_TAG}" .
docker push "${IMAGE_TAG}"
# Resolve the pushed manifest digest in Artifact Registry and set IMAGE_DIGEST_URI to image@sha256:...
gcloud run deploy "${SERVICE}" --project "${PROJECT}" --region "${REGION}" \
  --image "${IMAGE_DIGEST_URI}" --service-account "${RUNTIME_SERVICE_ACCOUNT}" \
  --iap --no-allow-unauthenticated --cpu 1 --memory 512Mi --cpu-throttling \
  --min-instances 0 --max-instances 1 --concurrency 8 --timeout 50s \
  --startup-probe 'httpGet.path=/ready,httpGet.port=8080,periodSeconds=5,failureThreshold=12' \
  --liveness-probe 'httpGet.path=/health,httpGet.port=8080,periodSeconds=30' \
  --set-env-vars "CAMPAIGNRELAY_RUNTIME=pilot,CAMPAIGNRELAY_GA4_MODE=fixture,CAMPAIGNRELAY_IAP_AUDIENCE=${IAP_AUDIENCE},CAMPAIGNRELAY_IAP_SUBJECT=${PILOT_SUBJECT}"

gcloud iap web add-iam-policy-binding --resource-type=cloud-run --service="${SERVICE}" \
  --project="${PROJECT}" --region="${REGION}" \
  --member="user:${PILOT_EMAIL}" --role=roles/iap.httpsResourceAccessor
```

3. Confirm anonymous and wrong-tenant denial, session expiry and revocation, frontend/backend identities, same-origin delivery, synthetic reports and rollback. Configure a log filter so request logs containing full URLs are excluded from the pilot's retained logging destination. Retain only redacted audit events and system health signals. Review quota and billing alerts. [Health checks](https://docs.cloud.google.com/run/docs/configuring/healthchecks)
4. A later, separately approved live revision uses Cloud Run service identity as ADC. Enable `iamcredentials.googleapis.com` and `analyticsdata.googleapis.com` as required in the credential and quota projects. Grant the runtime account Token Creator **only on the approved impersonation target**. That target must already have read-only access to BrushBeats DEV alone. Set `CAMPAIGNRELAY_GA4_IMPERSONATE_SERVICE_ACCOUNT` to the target principal, then explicitly enable the pilot live gate and live mode after review. The adapter requests only `analytics.readonly`. No service-account keys are needed. Treat any future secrets as Secret Manager values with per-secret permissions. [Cloud Run service identity](https://docs.cloud.google.com/run/docs/configuring/services/service-identity)

### Cost and rollback

At 10,000 requests per month, two billed seconds per request, 1 vCPU, 512 MiB, and zero idle instances, the estimate is **US$0 for Cloud Run compute and requests if the shared free tier remains available**. That model uses about 20,000 vCPU-seconds and 10,000 GiB-seconds. Carry a provisional **US$0–5 per month** planning allowance for a low-traffic test, with image storage, logs, builds and transfer measured separately. Direct IAP avoids a load balancer. Estimate excludes paid identity options and sustained traffic. A billing budget is an alert and does not cap charges. [Cloud Run pricing](https://cloud.google.com/run/pricing) · [Direct IAP cost](https://cloud.google.com/blog/products/serverless/iap-integration-with-cloud-run)

Record the container digest, build SHA and known-good fixture revision before sending traffic to a later revision. To roll back, shift 100% of traffic to the verified fixture revision:

```bash
gcloud run services update-traffic "${SERVICE}" --project "${PROJECT}" --region "${REGION}" \
  --to-revisions "${KNOWN_GOOD_FIXTURE_REVISION}=100"
```

Keep IAP enabled and confirm the active revision through `/api/build`. Never roll back to a revision whose subject allowlist would undo an access revocation.
