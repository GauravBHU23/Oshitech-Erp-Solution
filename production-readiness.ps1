[CmdletBinding()]
param(
  [string]$ApiBaseUrl = "http://127.0.0.1:8000",
  [string]$FrontendUrl = "http://127.0.0.1:3000",
  [int]$MaxBackupAgeHours = 36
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
Check "Latest backup fresh and readable" {
  $backup = Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot "runtime-logs\backups") -Filter "oshitech-*.dump" -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  if (-not $backup) { throw "No backup dump found" }
  if ($backup.Length -lt 5) { throw "Backup is empty" }
  $ageHours = [math]::Round(((Get-Date) - $backup.LastWriteTime).TotalHours, 1)
  if ($ageHours -gt $MaxBackupAgeHours) { throw "Latest backup $($backup.Name) is $ageHours hours old (limit: $MaxBackupAgeHours h)" }
  if (Get-Command pg_restore -ErrorAction SilentlyContinue) {
    $null = & pg_restore --list $backup.FullName 2>&1
    if ($LASTEXITCODE -ne 0) { throw "pg_restore --list failed for $($backup.Name)" }
  }
}
Check "Production state and live processes" {
  $statePath = Join-Path $PSScriptRoot "runtime-logs\production-stack\services.json"
  if (-not (Test-Path $statePath)) { throw "Production stack is not recorded as running" }
  $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
  $entries = @($state.processes)
  if ($entries.Count -eq 0) { throw "No processes recorded in services.json" }
  $dead = @()
  foreach ($entry in $entries) {
    $proc = Get-Process -Id ([int]$entry.id) -ErrorAction SilentlyContinue
    if (-not $proc) {
      $dead += "$($entry.name)(pid=$($entry.id))"
      continue
    }
    if ($entry.startTimeTicks -and $proc.StartTime.ToUniversalTime().Ticks -ne [int64]$entry.startTimeTicks) {
      $dead += "$($entry.name)(pid=$($entry.id),reused)"
    }
  }
  if ($dead.Count -gt 0) { throw "Stopped or stale processes in services.json: $($dead -join ', ')" }
}
Check "Auto-submit heartbeat fresh" {
  $hb = Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot "runtime-logs\web-cluster") -Filter "auto-submit-heartbeat" -Recurse -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  if (-not $hb) { throw "No auto-submit-heartbeat file found" }
  $ageMin = [math]::Round(((Get-Date) - $hb.LastWriteTime).TotalMinutes, 1)
  if ($ageMin -gt 5) { throw "Auto-submit heartbeat is $ageMin minutes old (limit: 5 min)" }
}

$results | Format-Table -AutoSize
if ($results.Status -match '^FAIL') { exit 1 }
Write-Host "Production readiness checks passed."
