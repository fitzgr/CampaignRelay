# Stage D · Proposed read-only real advertiser trial

Stage C passed against a non-serving test advertiser. It verified SDK connectivity, the direct test-account role and the bounded request path. Stage D is a separate proposal. The test project, test reader, private GA4 pilot and public synthetic preview are separate from the proposed trial.

The mock-tested `campaignrelay.ads_reporting.AdsReportingTrial` adapter and offline-by-default operator runner are already in the repository. The runner has no hosted route. It rechecks the binding before and after each read and prints status, attempt count and timing. The bounded trial validates the read path and response shape. An explicit `--write-report` saves the validated result locally after a successful read. The runner still prints only sanitized status, request count and timing.

## Approval 1 · Isolated configuration

Grant completed Ads Stage D Console setup for **CampaignRelay Ads Reporting** (`campaignrelay-ads-reporting`, project number `643832574935`, **No organization**). Read-only Cloud preflight verified the active project, unlinked billing, both required APIs, the active `campaignrelay-ads-reader` service account with zero user-managed keys, and the direct operator binding on that service account. The custom role `stageDAdsTokenMinter` (**CampaignRelay Ads Token Minter**) contains only `iam.serviceAccounts.getAccessToken`.

Grant verified Explorer access (2,880 real-account operations per day), a real advertiser with no linked manager accounts, and the reader's direct **Read-only** grant. The Ads grant displays **Never** for expiry. Manual Ads and IAM revocation is mandatory when the trial ends or is abandoned. Stage C remains in its separate Test environment. No reader token or Ads API request was used for preflight. [Google Ads API access levels](https://developers.google.com/google-ads/api/docs/api-policy/access-levels)

The runner pins `campaignrelay-ads-reader@campaignrelay-ads-reporting.iam.gserviceaccount.com`. Verify the scoped Cloud grant in **IAM & Admin → Service Accounts → reader email → Principals with access** and the Ads grant in the client advertiser under **Admin → Access and security → Users**. Keep the authorized BrushBeats DEV account, campaign, dates and Console totals in ignored local files. [Service account IAM](https://docs.cloud.google.com/iam/docs/manage-access-service-accounts) · [Ads access management](https://support.google.com/google-ads/answer/6372672)

## Approval 2 · Bounded DEV reporting trial

The offline default command is `python scripts/run_ads_reporting_trial.py .tokens/ads-stage-d/config.json`, from an isolated environment with the local package installed. The ignored JSON uses `reference_application` (BrushBeats), `project_id`, `reader`, `source_principal`, `api_version`, `tenant`, `application`, `environment`, `customer_id`, `campaign_id`, `currency`, `time_zone`, `start`, `end`, `expires` and `execution_approved`. Dates use ISO format and expiry includes an offset. Keep execution approval false during setup. After separate approval, confirm the exact config, operator credential source and expiry, then pass the explicitly selected operator's temporary source token through stdin to the same command with `--execute`. The runner never reads application default credentials, requires the reviewed SDK pin, creates an exclusive local attempt marker before token exchange, and outputs only sanitized timing, status and request count. Do not clear the marker for a retry.

Grant separately approved a metadata-only verification. One Search returned one matching real, non-manager advertiser row in 1,017.3 ms, with CAD currency and an IANA time zone consistent with the Console's Eastern Time setting. The exact returned identifier was saved privately. The metadata approval is closed, its separate attempt marker is retained, and temporary credentials were discarded. The historical runner requires its own approval and exact metadata equality before requesting campaign totals. [Google Ads customer fields](https://developers.google.com/google-ads/api/fields/v26/customer#customer.time_zone)

The current runtime pin is `google-ads==34.0.0` for API `v26`. Set `environment` to `development` and use a ten-digit, hyphen-free customer ID string. For execution only, set the approved expiry within 15 minutes of launch. Use the dedicated, non-default `campaignrelay-ads-reporting` gcloud configuration and verify the explicit source account matches the private `source_principal`. The gcloud configuration must have no impersonation or access-token override. Keep the existing test and GA4 credential contexts out of this shell. [Python/API compatibility](https://developers.google.com/google-ads/api/docs/sunset-dates#supported-client-library-versions) · [gcloud token command](https://docs.cloud.google.com/sdk/gcloud/reference/auth/print-access-token)

After separate execution approval only, use PowerShell to capture the **operator's** token in memory and send it through stdin without echoing it. Use the isolated Python environment and substitute the private approved account and dedicated gcloud configuration names.

```powershell
$stageDOperator = '<approved operator email>'
$stageDGcloudConfig = '<isolated reporting gcloud configuration>'
try {
    $stageDToken = gcloud auth print-access-token $stageDOperator --configuration=$stageDGcloudConfig --quiet
    if ($LASTEXITCODE -ne 0 -or @($stageDToken).Count -ne 1 -or
        [string]::IsNullOrWhiteSpace($stageDToken)) {
        throw 'Stage D stopped before the runner received a source credential.'
    }
    $stageDToken | python scripts/run_ads_reporting_trial.py .tokens/ads-stage-d/config.json --execute
    if ($LASTEXITCODE -ne 0) { throw 'Stage D stopped. Review the sanitized result before any further action.' }
} finally {
    Remove-Variable stageDToken -ErrorAction SilentlyContinue
}
```

The runner exchanges that source token once for a five-minute reader token scoped to `https://www.googleapis.com/auth/adwords`. Google Ads Read-only and the fixed Search calls enforce the read boundary. No service-account key, developer token, manager routing header or Ads refresh token is required.

Synthetic fixtures cover unexpected advertiser or campaign, explicit zeros and empty responses, pagination, denial, quota, timeouts and revoked bindings, plus the separate local report output. Confirm exact SDK pin, fields, date filters, and project limits from current docs at approval time. Start with one isolated local process and up to two Search attempts with no retries or pagination. A second read is permitted only after metadata validation succeeds and both requests are expressly approved. Proposed timeout is 10 seconds per Search.

1. Read metadata for the one approved customer. Match the returned ID and require `test_account=false` and `manager=false`. Confirm currency and timezone before comparing results. Stop on any mismatch, unexpected response or failure.
2. Read an unsegmented aggregate for one pre-approved campaign over seven completed advertiser-local days. Fix the query shape server-side and validate campaign ID and dates before constructing the request. Select campaign ID, impressions, clicks, spend in micros and Ads-reported conversions. Keep the request bounded to one row and reject pagination, foreign/duplicate rows or incomplete results. Derive CTR, average CPC and cost per conversion only with complete evidence and positive denominators. Keep empty and explicit zero results distinct. Do not combine Ads conversions with GA4 events without an approved conversion mapping. [Google Ads reporting](https://developers.google.com/google-ads/api/docs/reporting/overview)

## Optional local historical report

Append `--write-report` to the approved `--execute` command to save `.tokens/ads-stage-d/report.json`. The runner uses this fixed ignored path, refuses to overwrite an existing file and requires a current binding at delivery. It restricts the file to the running user on Windows and uses owner-only permissions on POSIX. If the attempt fails, it discards the unfinished output. Keep the aggregate in private local storage and exclude it from GitHub, application logs and dashboards.

The versioned JSON records advertiser and campaign scope, currency, the inclusive seven-day period and advertiser time zone, provider/API/SDK and UTC retrieval provenance, and completeness. It includes impressions, clicks, exact spend as integer micros and a decimal string in account currency, Ads conversions, CTR as a fraction, CPC and cost per conversion in account currency. Undefined ratios are null. An empty result has null metrics. A returned zero-activity aggregate retains its numeric zeros and zero spend. Completeness describes whether the expected aggregate was returned, and does not establish that historical conversions have stopped changing.

The ignored baseline and comparison helper are prepared alongside the private configuration. The local `execute-approved.ps1` wrapper defaults to writing the report and checks the approval and credential context before obtaining the operator token. After a separately approved run, `python .tokens/ads-stage-d/compare-report.py` compares the matching advertiser, campaign, currency and dates locally. It matches counts and conversions exactly and compares spend at Console display precision. It checks the derived metrics separately and expects null cost per conversion when conversions are zero. The helper emits only match indicators.

Store no raw API or performance payloads in GitHub or logs. For acceptance, record sanitized result, duration, actual call count, scope verification, completeness and rollback status. Use authorized private Console comparisons only if the operator approves the same account, campaign and dates. Quotas are ceilings, not a grant to increase the test volume. No attempts against unrelated or production-bound CampaignRelay applications.

## Historical trial acceptance · 2026-12-06

The separately approved historical trial completed. Advertiser metadata matched the approved scope before the request for the one authorized campaign aggregate. The runner returned `complete` with two Search attempts in 830.3 ms, including report serialization after client setup. Local execution took 7.554 s including setup and approval reset. One five-minute reader token was used. There were no retries or pagination.

The complete aggregate matched the private Console baseline, including spend at Console display precision and calculated ratios. The report remains in ignored storage with a protected current-user-only Windows ACL. Historical approval is disabled, the attempt marker is retained, and temporary credentials were discarded. Grant confirmed manual removal of the Google Ads Read-only service account grant and the Cloud IAM **CampaignRelay Ads Token Minter** grant. Stage D is closed. The private report and infrastructure were preserved.

## Revocation and rollout

Stop on identity, authorization, quota, privacy, unsupported role, or cost issues. Close the local runner, clear credentials and set `execution_approved=false`. Remove the reader from the advertiser's **Admin → Access and security → Users**, then remove the operator's role binding from the reader's **Principals with access**. Verify both removals manually, including after a failed or abandoned trial. The Ads grant has no automatic expiration. Confirm the existing fixture view and v0.7 pilot are unchanged. A sustained or hosted real-account integration requires separate approval of the exact scanned image, retention, IAP/authorization acceptance, observability, spend safeguards and rollback. No campaign changes, billing changes, external AI or promotion are part of this proposal.
