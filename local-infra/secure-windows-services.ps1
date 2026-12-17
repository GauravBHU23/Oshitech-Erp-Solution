#Requires -RunAsAdministrator

$ErrorActionPreference = "Stop"
$logDirectory = Join-Path $env:LOCALAPPDATA "Oshitech\local-stack"
$transcriptPath = Join-Path $logDirectory "secure-windows-services.log"
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
Start-Transcript -Path $transcriptPath -Append | Out-Null
trap {
    Write-Error -ErrorRecord $_
    Stop-Transcript | Out-Null
    exit 1
}

$netdataConfigPath = "C:\Program Files\Netdata\etc\netdata\netdata.conf"
$netdataServiceName = "Netdata"
$netdataPort = 19999

function Set-NetdataWebSetting([string]$Section, [string]$Name, [string]$Value) {
    $pattern = "(?im)^[ \t]*$([regex]::Escape($Name))[ \t]*=[^\r\n]*\r?$"
    $matches = [regex]::Matches($Section, $pattern)
    if ($matches.Count -gt 1) {
        throw "Netdata has multiple active '$Name' settings in its [web] section; resolve them manually."
    }
    if ($matches.Count -eq 1) {
        return [regex]::Replace($Section, $pattern, "$Name = $Value", 1)
    }
    return $Section.TrimEnd() + [Environment]::NewLine + "$Name = $Value" + [Environment]::NewLine
}

function Get-ListenAddresses([int]$Port) {
    return @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

function Assert-LoopbackOnly([string]$ServiceName, [int]$Port) {
    $listeners = @(Get-ListenAddresses $Port)
    if ($listeners.Count -eq 0) {
        throw "$ServiceName did not open port $Port after restart."
    }
    $nonLoopback = @($listeners | Where-Object { $_.LocalAddress -notin @("127.0.0.1", "::1") })
    if ($nonLoopback.Count -gt 0) {
        throw "$ServiceName still has a non-loopback listener on port $Port."
    }
}

$postgresServices = @(Get-Service | Where-Object { $_.Name -match "^postgresql-x64-" })
if ($postgresServices.Count -ne 1) {
    throw "Expected exactly one installed PostgreSQL Windows service; found $($postgresServices.Count)."
}
$postgresService = $postgresServices[0]
$postgresServiceInfo = Get-CimInstance Win32_Service -Filter "Name='$($postgresService.Name)'"
$dataDirectoryMatch = [regex]::Match([string]$postgresServiceInfo.PathName, '(?i)(?:^|\s)-D\s+"([^"]+)"')
if (-not $dataDirectoryMatch.Success) {
    throw "Could not safely determine the PostgreSQL data directory from its Windows service configuration."
}

$postgresDataDirectory = $dataDirectoryMatch.Groups[1].Value
$postgresConfigPath = Join-Path $postgresDataDirectory "postgresql.conf"
$postgresHbaPath = Join-Path $postgresDataDirectory "pg_hba.conf"
if (-not (Test-Path $postgresConfigPath) -or -not (Test-Path $postgresHbaPath)) {
    throw "PostgreSQL configuration files were not found in the service data directory."
}
if (-not (Test-Path $netdataConfigPath) -or -not (Get-Service -Name $netdataServiceName -ErrorAction SilentlyContinue)) {
    throw "Netdata Windows service or its expected configuration file is missing."
}

$postgresContent = [System.IO.File]::ReadAllText($postgresConfigPath)
$listenPattern = '(?im)^[ \t]*listen_addresses[ \t]*=[ \t]*''(?<value>[^'']*)''[ \t]*(?:#.*)?\r?$'
$listenMatches = [regex]::Matches($postgresContent, $listenPattern)
if ($listenMatches.Count -ne 1) {
    throw "Expected one active PostgreSQL listen_addresses setting; found $($listenMatches.Count)."
}

$autoConfigPath = Join-Path $postgresDataDirectory "postgresql.auto.conf"
if (Test-Path $autoConfigPath) {
    $autoConfigContent = [System.IO.File]::ReadAllText($autoConfigPath)
    if ([regex]::IsMatch($autoConfigContent, $listenPattern)) {
        throw "postgresql.auto.conf overrides listen_addresses; resolve that override before proceeding."
    }
}

foreach ($line in [System.IO.File]::ReadAllLines($postgresHbaPath)) {
    $trimmed = $line.Trim()
    if (-not $trimmed -or $trimmed.StartsWith("#")) { continue }
    $fields = $trimmed -split "\s+"
    if ($fields[0] -like "host*" -and $fields.Count -ge 5 -and
        $fields[3] -notin @("127.0.0.1/32", "::1/128")) {
        throw "pg_hba.conf contains a non-loopback host rule; it was not changed automatically."
    }
}

$postgresPortMatch = [regex]::Match($postgresContent, '(?im)^[ \t]*port[ \t]*=[ \t]*(?<port>\d+)[ \t]*(?:#.*)?\r?$')
$postgresPort = if ($postgresPortMatch.Success) { [int]$postgresPortMatch.Groups["port"].Value } else { 5432 }
$postgresNeedsChange = $listenMatches[0].Groups["value"].Value -ne "localhost"
$netdataOriginal = [System.IO.File]::ReadAllText($netdataConfigPath)
$webMatches = [regex]::Matches($netdataOriginal, '(?im)^[ \t]*\[web\][ \t]*$')
if ($webMatches.Count -ne 1) {
    throw "Expected one Netdata [web] section; found $($webMatches.Count)."
}

$webBodyStart = $webMatches[0].Index + $webMatches[0].Length
$remainingConfig = $netdataOriginal.Substring($webBodyStart)
$nextSection = [regex]::Match($remainingConfig, '(?m)^[ \t]*\[[^\r\n]+\]')
$webBodyLength = if ($nextSection.Success) { $nextSection.Index } else { $remainingConfig.Length }
$webSection = $remainingConfig.Substring(0, $webBodyLength)
$webSection = Set-NetdataWebSetting $webSection "bind to" "127.0.0.1"
$webSection = Set-NetdataWebSetting $webSection "allow connections from" "localhost"
$netdataUpdated = $netdataOriginal.Substring(0, $webBodyStart) + $webSection + $remainingConfig.Substring($webBodyLength)
$netdataNeedsChange = $netdataUpdated -ne $netdataOriginal

if ($postgresNeedsChange -and @(Get-NetTCPConnection -State Established -LocalPort $postgresPort -ErrorAction SilentlyContinue).Count -gt 0) {
    throw "PostgreSQL has established clients on port $postgresPort. Configurations were not changed; retry when they have disconnected."
}
if ($netdataNeedsChange -and @(Get-NetTCPConnection -State Established -LocalPort $netdataPort -ErrorAction SilentlyContinue).Count -gt 0) {
    throw "Netdata has established dashboard clients. Configurations were not changed; retry when they have disconnected."
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$postgresBackupPath = $null
$netdataBackupPath = $null
if ($postgresNeedsChange) {
    $postgresBackupPath = "$postgresConfigPath.bak-$timestamp"
    Copy-Item -LiteralPath $postgresConfigPath -Destination $postgresBackupPath
    $postgresUpdated = [regex]::Replace($postgresContent, $listenPattern, "listen_addresses = 'localhost'", 1)
}
if ($netdataNeedsChange) {
    $netdataBackupPath = "$netdataConfigPath.bak-$timestamp"
    Copy-Item -LiteralPath $netdataConfigPath -Destination $netdataBackupPath
}

$utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)
if ($postgresNeedsChange) {
    [System.IO.File]::WriteAllText($postgresConfigPath, $postgresUpdated, $utf8WithoutBom)
    Write-Host "PostgreSQL config backed up to: $postgresBackupPath"
}
if ($netdataNeedsChange) {
    [System.IO.File]::WriteAllText($netdataConfigPath, $netdataUpdated, $utf8WithoutBom)
    Write-Host "Netdata config backed up to: $netdataBackupPath"
}

if ($postgresNeedsChange) {
    if ($postgresService.Status -eq "Running") {
        Restart-Service -Name $postgresService.Name -ErrorAction Stop
    } else {
        Start-Service -Name $postgresService.Name -ErrorAction Stop
    }
    (Get-Service -Name $postgresService.Name).WaitForStatus("Running", [TimeSpan]::FromSeconds(60))
}
if ($netdataNeedsChange) {
    $netdataService = Get-Service -Name $netdataServiceName
    if ($netdataService.Status -eq "Running") {
        Restart-Service -Name $netdataServiceName -ErrorAction Stop
    } else {
        Start-Service -Name $netdataServiceName -ErrorAction Stop
    }
    (Get-Service -Name $netdataServiceName).WaitForStatus("Running", [TimeSpan]::FromSeconds(60))
}

Assert-LoopbackOnly "PostgreSQL" $postgresPort
Assert-LoopbackOnly "Netdata" $netdataPort
Write-Host "PostgreSQL and Netdata are now listening only on loopback."
Stop-Transcript | Out-Null
