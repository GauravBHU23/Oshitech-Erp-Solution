param([switch]$Watch, [int]$IntervalSeconds = 60, [int]$HeartbeatMinutes = 15)
# Production health monitor.
# Writes runtime-logs/health-status.json on every check and appends to runtime-logs/health-alerts.log:
#   - immediately when the status changes (OK -> PROBLEM, PROBLEM -> OK, or a different problem),
#   - and a heartbeat line every $HeartbeatMinutes while nothing changes, so the log always shows it is alive.
# Processes are found by their command line (no stale services.json needed).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$logs = Join-Path $root "runtime-logs"
$statusFile = Join-Path $logs "health-status.json"
$alerts = Join-Path $logs "health-alerts.log"
$autoSubmitHeartbeatGlob = Join-Path $logs "web-cluster\*\auto-submit-heartbeat"

$ProcessChecks = [ordered]@{
    "Django API"         = 'serve_production\.py'
    "Next.js website"    = 'next(\\dist\\bin\\next"?)?\s+start'
    "Celery worker"      = 'celery\s+-A\s+config\s+worker'
    "Celery beat"        = 'celery\s+-A\s+config\s+beat'
    "Exam auto-submit"   = 'stre_auto_submit_expired\s+--watch'
}

function Measure-Url([string]$Uri, [hashtable]$Headers = @{}) {
    $sw = [Diagnostics.Stopwatch]::StartNew()
    try {
        $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 -MaximumRedirection 0 -Uri $Uri -Headers $Headers
        return @{ ok = ($r.StatusCode -eq 200); code = [int]$r.StatusCode; ms = $sw.ElapsedMilliseconds; body = $r.Content }
    } catch {
        $code = 0
        if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
        return @{ ok = $false; code = $code; ms = $sw.ElapsedMilliseconds; body = "" }
    }
}

function Read-OshitechHealth {
    $issues = New-Object System.Collections.Generic.List[string]
    $info = [ordered]@{}

    # 1. Backend readiness (database + cache) straight from Django. Same headers the
    #    Next.js proxy sends, otherwise Django redirects plain HTTP to https.
    $api = Measure-Url "http://127.0.0.1:8000/api/ready/" @{ "X-Forwarded-Proto" = "https"; "Host" = "api.oshitech.in" }
    if ($api.ok) {
        try {
            $ready = $api.body | ConvertFrom-Json
            if ($ready.status -ne "ready") { $issues.Add("API not ready") }
            if (!$ready.checks.database) { $issues.Add("Database check failed") }
            if (!$ready.checks.cache) { $issues.Add("Redis cache check failed") }
        } catch { $issues.Add("API readiness reply unreadable") }
    } else { $issues.Add("Django API down (HTTP $($api.code))") }
    $info["api"] = "$($api.code) in $($api.ms) ms"
    if ($api.ok -and $api.ms -gt 3000) { $issues.Add("Django API slow ($($api.ms) ms)") }

    # 2. Website through Next.js, and the API through the Next.js proxy.
    $site = Measure-Url "http://127.0.0.1:3000/login/student"
    $info["website"] = "$($site.code) in $($site.ms) ms"
    if (!$site.ok) { $issues.Add("Website down (HTTP $($site.code))") }
    $proxy = Measure-Url "http://127.0.0.1:3000/api/ready/"
    if (!$proxy.ok) { $issues.Add("Website API proxy failing (HTTP $($proxy.code))") }

    # 3. Public URL through the Cloudflare tunnel.
    $public = Measure-Url "https://oshitech.in/api/ready/"
    $info["public"] = "$($public.code) in $($public.ms) ms"
    if (!$public.ok) { $issues.Add("oshitech.in not reachable from internet (HTTP $($public.code))") }

    # 4. Processes.
    try {
        $all = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='node.exe'" | Where-Object CommandLine)
        $running = @()
        foreach ($name in $ProcessChecks.Keys) {
            if ($all | Where-Object { $_.CommandLine -match $ProcessChecks[$name] }) { $running += $name }
            else { $issues.Add("$name process missing") }
        }
        if (Get-Process cloudflared -ErrorAction SilentlyContinue) { $running += "Cloudflare tunnel" }
        else { $issues.Add("Cloudflare tunnel process missing") }
        $info["processes"] = "$($running.Count)/$($ProcessChecks.Count + 1) running"
    } catch { $issues.Add("Process list unavailable") }

    # 5. Exam auto-submit sweep must have run in the last 3 minutes.
    $hb = Get-ChildItem -Path $autoSubmitHeartbeatGlob -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($hb) {
        $age = [int]((Get-Date) - $hb.LastWriteTime).TotalSeconds
        $info["exam_auto_submit"] = "last run $age s ago"
        if ($age -gt 180) { $issues.Add("Exam auto-submit stalled ($age s since last run)") }
    } else { $issues.Add("Exam auto-submit heartbeat missing") }

    # 6. Machine resources.
    try {
        $freeRamGb = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1)
        $freeDiskGb = [math]::Round((Get-Item $root).PSDrive.Free / 1GB, 1)
        $info["ram_free"] = "$freeRamGb GB"
        $info["disk_free"] = "$freeDiskGb GB"
        if ($freeRamGb -lt 1) { $issues.Add("Low RAM ($freeRamGb GB free)") }
        if ($freeDiskGb -lt 10) { $issues.Add("Low disk ($freeDiskGb GB free)") }
    } catch { $issues.Add("System counters unavailable") }

    # 7. Redis memory.
    try {
        $cli = Join-Path $env:USERPROFILE "redis-windows\redis-cli.exe"
        $memory = (& $cli -h 127.0.0.1 -p 6379 INFO memory) -join "`n"
        if ($memory -notmatch '(?m)^used_memory:(\d+)') { throw "Missing usage" }
        $used = [long]$Matches[1]
        if ($memory -notmatch '(?m)^maxmemory:(\d+)') { throw "Missing limit" }
        $limit = [long]$Matches[1]
        if ($limit -eq 0) { $issues.Add("Redis memory limit disabled"); $info["redis"] = "no limit" }
        else {
            $pct = [math]::Round(100 * $used / $limit)
            $info["redis"] = "$pct% used"
            if ($pct -ge 80) { $issues.Add("Redis memory $pct% used") }
        }
    } catch { $issues.Add("Redis not answering") }

    # 8. Backups.
    $latest = Get-ChildItem -LiteralPath (Join-Path $logs "backups") -Filter *.dump -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($latest) { $info["last_backup"] = $latest.LastWriteTime.ToString("yyyy-MM-dd HH:mm") }
    if (!$latest -or !$latest.Length -or $latest.LastWriteTime -lt (Get-Date).AddHours(-48)) { $issues.Add("No database backup in last 48 hours") }

    return @{ issues = @($issues); info = $info }
}

function Write-HealthLine([string]$Line) {
    # Keep the log small: rotate at 5 MB.
    if ((Test-Path $alerts) -and (Get-Item $alerts).Length -gt 5MB) { Move-Item -Force $alerts "$alerts.1" }
    Add-Content -LiteralPath $alerts -Value $Line -Encoding UTF8
}

$previous = $null
$lastWritten = [datetime]::MinValue
Write-HealthLine "$(Get-Date -Format o) MONITOR STARTED (pid $PID, every $IntervalSeconds s, heartbeat every $HeartbeatMinutes min)"
do {
    $result = Read-OshitechHealth
    $issues = $result.issues
    $now = Get-Date
    $state = if ($issues.Count) { "PROBLEM" } else { "OK" }
    $details = ($result.info.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join "; "
    $summary = if ($issues.Count) { $issues -join " | " } else { "all services healthy" }

    @{ checked = $now.ToString("o"); status = $state; issues = $issues; details = $result.info; monitorPid = $PID } |
        ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $statusFile -Encoding UTF8

    $changed = $summary -ne $previous
    if ($changed -or ($now - $lastWritten).TotalMinutes -ge $HeartbeatMinutes) {
        $tag = if ($changed -and $previous) { if ($issues.Count) { "$state (changed)" } else { "RECOVERED" } } else { $state }
        Write-HealthLine "$($now.ToString('o')) $tag - $summary - $details"
        Write-Output "$tag - $summary"
        $previous = $summary
        $lastWritten = $now
    }
    if ($Watch) { Start-Sleep -Seconds $IntervalSeconds }
} while ($Watch)
