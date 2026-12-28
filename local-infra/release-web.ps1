param([Parameter(Mandatory)][ValidateSet("api","frontend")][string]$Service,
      [ValidateSet(".next-verified",".next-stable",".next-delivery",".next-footer",".next-artwork",".next-social",".next-layout",".next-school",".next-compact",".next-attendance",".next-attendance-pdf",".next-online-monitor",".next-question-bank",".next-exam-metrics",".next-exam-bands",".next-section-timers",".next-section-timers-final",".next-recovery-otp",".next-education-erp",".next-candidate-exam",".next-phonepe-referrer",".next-status-details")][string]$Build=".next-verified")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$state = Join-Path $root "runtime-logs\production-stack\services.json"
$records = Get-Content $state -Raw | ConvertFrom-Json
$isApi = $Service -eq "api"
$hostHeader = if ($isApi) {"Host: api.oshitech.in"} else {"Host: oshitech.in"}
$label = if ($isApi) {"Django/Waitress"} else {"Next.js production"}
$record = $records.processes | Where-Object name -eq $label
$old = Get-Process -Id $record.id -ErrorAction SilentlyContinue
if ($old -and ($old.StartTime.ToUniversalTime().Ticks -ne $record.startTimeTicks -or $old.Path -ne $record.path)) {throw "Service identity changed"}
$work = Join-Path $root $(if ($isApi) {"backend"} else {"frontend"})
$env:API_URL = "http://127.0.0.1:8000"
$env:DJANGO_SETTINGS_MODULE = "config.settings.prod"
$env:REDIS_CACHE_URL = "redis://127.0.0.1:6379/2"
$env:CELERY_BROKER_URL = "redis://127.0.0.1:6379/0"
$env:CELERY_RESULT_BACKEND = "redis://127.0.0.1:6379/1"
$env:WINDOWS_BACKEND_WORKERS = "4"
$env:NODE_ENV = "production"
$stamp = Get-Date -Format yyyyMMddHHmmss
$log = Join-Path $root "runtime-logs\production-stack\$Service-$stamp"
if ($isApi) {
    $arguments = @((Join-Path $work "serve_production.py"))
if ($old -and $old.Path -ne (Join-Path $work ".venv\Scripts\python.exe")) {throw "Unexpected Python"}
    $endpoint = "http://127.0.0.1:8000/api/ready/"
} else {
    $prior = if ($Build -eq ".next-status-details") {".next-phonepe-referrer"} elseif ($Build -eq ".next-phonepe-referrer") {".next"} elseif ($Build -in @(".next-candidate-exam",".next-education-erp")) {".next-recovery-otp"} elseif ($Build -eq ".next-recovery-otp") {".next-section-timers-final"} elseif ($Build -eq ".next-section-timers-final") {".next-section-timers"} elseif ($Build -eq ".next-section-timers") {".next-exam-bands"} elseif ($Build -eq ".next-exam-bands") {".next-exam-metrics"} elseif ($Build -eq ".next-exam-metrics") {".next-online-monitor"} elseif ($Build -eq ".next-question-bank") {".next-online-monitor"} elseif ($Build -eq ".next-online-monitor") {".next-attendance-pdf"} elseif ($Build -eq ".next-attendance-pdf") {".next-attendance"} elseif ($Build -eq ".next-attendance") {".next-compact"} elseif ($Build -eq ".next-compact") {".next-school"} elseif ($Build -eq ".next-school") {".next-layout"} elseif ($Build -eq ".next-layout") {".next-artwork"} elseif ($Build -eq ".next-social") {".next-artwork"} elseif ($Build -eq ".next-artwork") {".next-footer"} elseif ($Build -eq ".next-footer") {".next-delivery"} elseif ($Build -in @(".next-stable",".next-delivery")) {".next-verified"} else {".next"}
    if (!(Test-Path "$work\$Build\BUILD_ID") -or !(Test-Path "$work\$prior\BUILD_ID")) {throw "Missing release or fallback"}
    $arguments = @((Join-Path $work "node_modules\next\dist\bin\next"),"start","--hostname","127.0.0.1","--port","3000")
    $endpoint = "http://127.0.0.1:3000/login/student"
}
foreach ($file in @($arguments[0],$record.path)) { if (!(Test-Path -LiteralPath $file)) {throw "Missing executable or runner"} }
Copy-Item -LiteralPath $state -Destination "$log.previous.json"
function Start-OshitechWeb([bool]$fallback) {
    if ($fallback) { $env:OSHI_CLUSTER = "0" }
    $env:DJANGO_DB_POOL_SIZE = if ($fallback) {"0"} else {"8"}
    if (!$isApi) { $env:NEXT_DIST_DIR = if ($fallback) {$prior} else {$Build} }
    $p = Start-Process -WindowStyle Hidden -FilePath $record.path -ArgumentList $arguments -WorkingDirectory $work -PassThru -RedirectStandardOutput "$log.$fallback.out" -RedirectStandardError "$log.$fallback.err"
    $record.id = $p.Id
    $record.startTimeTicks = $p.StartTime.ToUniversalTime().Ticks
    $records | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$state.new" -Encoding UTF8
    [IO.File]::Replace("$state.new",$state,"$log.$fallback.bak")
    $until = (Get-Date).AddSeconds(180)
    while (!$p.HasExited -and (Get-Date) -lt $until) {
        $code = curl.exe -s -o NUL --max-time 5 -w "%{http_code}" -H $hostHeader -H "X-Forwarded-Proto: https" $endpoint
        if ($code -eq "200") {return $true}
        Start-Sleep -Seconds 2
    }
    if (!$p.HasExited) {taskkill.exe /PID $p.Id /T /F | Out-Null}
    return $false
}
if ($old -and !$old.HasExited) {
    taskkill.exe /PID $old.Id /T /F | Out-Null
    if ($LASTEXITCODE -ne 0 -and (Get-Process -Id $old.Id -ErrorAction SilentlyContinue)) {throw "Could not stop recorded service"}
}
if (!(Start-OshitechWeb $false)) {
    if (!(Start-OshitechWeb $true)) {throw "Fallback failed"}
    throw "Restored fallback settings"
}
Write-Output "$Service HTTP 200 PID $($record.id)"
