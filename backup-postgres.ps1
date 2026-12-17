[CmdletBinding()]
param(
  [string]$BackupDirectory = (Join-Path $PSScriptRoot "runtime-logs\backups"),
  [int]$KeepDays = 14
)

$ErrorActionPreference = "Stop"
if (-not $env:DATABASE_URL -or $env:DATABASE_URL -match "REAL_USER|REAL_PASSWORD|REAL_DATABASE") {
  foreach ($envFile in @(
    (Join-Path $PSScriptRoot "backend\.env.local"),
    (Join-Path $PSScriptRoot "backend\.env")
  )) {
    if (-not (Test-Path -LiteralPath $envFile)) { continue }
    $line = Get-Content -LiteralPath $envFile | Where-Object { $_ -match '^\s*DATABASE_URL\s*=' } | Select-Object -First 1
    if ($line) {
      $env:DATABASE_URL = ($line -replace '^\s*DATABASE_URL\s*=\s*', '').Trim().Trim('"').Trim("'")
      break
    }
  }
}
if (-not $env:DATABASE_URL -or $env:DATABASE_URL -match "REAL_USER|REAL_PASSWORD|REAL_DATABASE") {
  throw "A real DATABASE_URL is required. Set it in backend\.env.local or the current PowerShell session."
}
$pgDump = (Get-Command pg_dump.exe -ErrorAction SilentlyContinue).Source
if (-not $pgDump) { throw "pg_dump.exe is not on PATH. Install PostgreSQL client tools first." }

New-Item -ItemType Directory -Path $BackupDirectory -Force | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$output = Join-Path $BackupDirectory "oshitech-$stamp.dump"
& $pgDump --dbname=$env:DATABASE_URL --format=custom --file=$output --no-owner --no-privileges
if ($LASTEXITCODE -ne 0) { Remove-Item -LiteralPath $output -Force -ErrorAction SilentlyContinue; throw "pg_dump failed with exit code $LASTEXITCODE." }

$cutoff = (Get-Date).AddDays(-[Math]::Max(1, $KeepDays))
Get-ChildItem -LiteralPath $BackupDirectory -Filter "oshitech-*.dump" -File -ErrorAction SilentlyContinue |
  Where-Object LastWriteTime -lt $cutoff |
  Remove-Item -Force
Write-Host "PostgreSQL backup written to $output"
