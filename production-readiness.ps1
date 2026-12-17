[CmdletBinding()]
param(
  [string]$ApiBaseUrl = "http://127.0.0.1:8000",
  [string]$FrontendUrl = "http://127.0.0.1:3000"
)

$ErrorActionPreference = "Stop"
$results = [System.Collections.Generic.List[object]]::new()
function Check($Name, [scriptblock]$Action) {
  try { & $Action; $results.Add([pscustomobject]@{ Check = $Name; Status = "PASS" }) }
  catch { $results.Add([pscustomobject]@{ Check = $Name; Status = "FAIL: $($_.Exception.Message)" }) }
}

Check "API health" {
  $r = Invoke-WebRequest -UseBasicParsing -Uri "$ApiBaseUrl/api/health/" -Headers @{ Host = "api.oshitech.in"; "X-Forwarded-Proto" = "https" } -TimeoutSec 8
  if ($r.StatusCode -ne 200) { throw "HTTP $($r.StatusCode)" }
}
Check "Public notices API" {
  $r = Invoke-WebRequest -UseBasicParsing -Uri "$ApiBaseUrl/api/v1/public-notices/" -Headers @{ Host = "api.oshitech.in"; "X-Forwarded-Proto" = "https" } -TimeoutSec 8
  if ($r.StatusCode -ne 200) { throw "HTTP $($r.StatusCode)" }
}
Check "Frontend" {
  $r = Invoke-WebRequest -UseBasicParsing -Uri $FrontendUrl -TimeoutSec 8
  if ($r.StatusCode -ne 200) { throw "HTTP $($r.StatusCode)" }
}
Check "Latest backup exists" {
  $backup = Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot "runtime-logs\backups") -Filter "oshitech-*.dump" -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  if (-not $backup) { throw "No backup dump found" }
  if ($backup.Length -lt 5) { throw "Backup is empty" }
}
Check "Production state" {
  if (-not (Test-Path (Join-Path $PSScriptRoot "runtime-logs\production-stack\services.json"))) { throw "Production stack is not recorded as running" }
}

$results | Format-Table -AutoSize
if ($results.Status -match '^FAIL') { exit 1 }
Write-Host "Production readiness checks passed."
