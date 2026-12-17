[CmdletBinding()]
param(
  [Parameter(Mandatory = $false)]
  [string]$BackupFile
)

$ErrorActionPreference = "Stop"
$pgRestore = (Get-Command pg_restore.exe -ErrorAction SilentlyContinue).Source
if (-not $pgRestore) { throw "pg_restore.exe is not on PATH. Install PostgreSQL client tools first." }

if (-not $BackupFile) {
  $BackupFile = Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot "runtime-logs\backups") -Filter "oshitech-*.dump" -File |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $BackupFile -or -not (Test-Path -LiteralPath $BackupFile)) {
  throw "No PostgreSQL backup dump found. Pass -BackupFile explicitly."
}

$entries = & $pgRestore --list $BackupFile 2>&1
if ($LASTEXITCODE -ne 0) { throw "Backup archive validation failed for $BackupFile.`n$($entries -join "`n")" }
$entryCount = @($entries | Where-Object { $_ -and $_ -notmatch '^\s*;' }).Count
Write-Host "Backup archive is valid: $BackupFile"
Write-Host "Restorable archive entries: $entryCount"
Write-Host "This check is non-destructive; it did not connect to or modify PostgreSQL."
