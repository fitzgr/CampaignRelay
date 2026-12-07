param(
    [Parameter(Mandatory)][ValidateSet('pagespeed', 'crux', IgnoreCase = $false)][string] $Provider,
    [Parameter(Mandatory)][ValidateSet('mobile', 'desktop', IgnoreCase = $false)][string] $Device
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$trialDirectory = Join-Path $root '.tokens/web-health'
$approvalPath = Join-Path $trialDirectory 'approval.json'
$approval = Get-Content -Raw -LiteralPath $approvalPath | ConvertFrom-Json
$slot = "$Provider-$Device"
if ($approval.execution_approved -isnot [bool] -or -not $approval.execution_approved -or
    $approval.target -cne 'https://brushbeats.ca/' -or $approval.slots -cnotcontains $slot) {
    throw 'This Website Health trial slot has no execution approval.'
}
$now = [DateTimeOffset]::UtcNow
$expires = [DateTimeOffset]$approval.expires
if ($expires -le $now -or $expires -gt $now.AddMinutes(15)) {
    throw 'The Website Health approval window is missing or expired.'
}
if ((Test-Path -LiteralPath (Join-Path $trialDirectory "$slot.attempted")) -or
    (Test-Path -LiteralPath (Join-Path $trialDirectory "$slot.json"))) {
    throw 'This Website Health trial slot already has an attempt or result.'
}

$keyLabel = if ($Provider -ceq 'pagespeed') { 'CampaignRelay PageSpeed' } else { 'CampaignRelay CrUX' }
try {
    $webHealthKey = Read-Host -MaskInput "Enter the $keyLabel key for $slot"
    if ($webHealthKey -cnotmatch '^[A-Za-z0-9_-]{20,128}$') {
        throw 'The key format is invalid. No request was made.'
    }
    $webHealthKey | & python (Join-Path $PSScriptRoot 'run_web_health_trial.py') $Provider $Device --execute
    if ($LASTEXITCODE -ne 0) { throw 'The trial stopped. Review the sanitized result before continuing.' }
} finally {
    Remove-Variable webHealthKey -ErrorAction SilentlyContinue
}
