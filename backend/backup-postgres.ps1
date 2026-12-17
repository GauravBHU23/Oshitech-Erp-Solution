[CmdletBinding()]
param(
  [string]$BackupDirectory = (Join-Path $PSScriptRoot "..\runtime-logs\backups"),
  [int]$KeepDays = 14
)

$rootScript = Join-Path $PSScriptRoot "..\backup-postgres.ps1"
if (-not (Test-Path -LiteralPath $rootScript)) {
  throw "Root backup script was not found at $rootScript"
}
& $rootScript -BackupDirectory $BackupDirectory -KeepDays $KeepDays
exit $LASTEXITCODE
