[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
$waitressRunner = Join-Path $backend "serve_production.py"
$nextCli = Join-Path $frontend "node_modules\next\dist\bin\next"
# Keep the process state beside the deployment logs so the no-Docker launcher
# works for service accounts and sandboxed Windows users without relying on a
# profile directory that may be read-only.
$stateDir = Join-Path $root "runtime-logs\production-stack"
$stateFile = Join-Path $stateDir "services.json"
$logDir = Join-Path $root "runtime-logs"

if ($CheckOnly -and $Stop) {
    throw "Use only one of -CheckOnly or -Stop."
}

function Write-Info([string]$Message) {
    Write-Host "[production-stack] $Message" -ForegroundColor Cyan
}

function Get-ProcessRecord($Process, [string]$Name) {
    $current = Get-Process -Id $Process.Id -ErrorAction Stop
    return [pscustomobject]@{
        name = $Name
        id = $current.Id
        path = $current.Path
        startTimeTicks = $current.StartTime.ToUniversalTime().Ticks
    }
}

function Save-ProcessState($Processes) {
    New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
    [pscustomobject]@{ processes = @($Processes) } |
        ConvertTo-Json -Depth 4 |
        Set-Content -LiteralPath $stateFile -Encoding UTF8
}

function Get-ChildProcesses([int]$ParentId) {
    $children = @(
        Get-CimInstance -ClassName Win32_Process `
            -Filter ("ParentProcessId = {0}" -f $ParentId) `
            -ErrorAction SilentlyContinue
    )
    foreach ($child in $children) {
        [pscustomobject]@{
            id = [int]$child.ProcessId
            parentId = [int]$child.ParentProcessId
            executablePath = $child.ExecutablePath
            commandLine = $child.CommandLine
        }
    }
}

function Test-ManagedChildProcess($Process, [string]$ServiceName) {
    if ([IO.Path]::GetFileName($Process.executablePath) -ine "python.exe") {
        return $false
    }

    switch ($ServiceName) {
        "Django/Waitress" { return $Process.commandLine -like "*\backend\serve_production.py*" }
        "Celery worker" { return $Process.commandLine -match "(?i)(^|\s)-m\s+celery\b.*\bworker\b" }
        "Celery Beat" { return $Process.commandLine -match "(?i)(^|\s)-m\s+celery\b.*\bbeat\b" }
        default { return $false }
    }
}

function Stop-RecordedProcesses($Processes) {
    foreach ($entry in $Processes) {
        $process = Get-Process -Id ([int]$entry.id) -ErrorAction SilentlyContinue
        if (-not $process) { continue }

        $matchesLauncher = $false
        try {
            $matchesLauncher = (
                $process.Path -eq $entry.path -and
                $process.StartTime.ToUniversalTime().Ticks -eq [long]$entry.startTimeTicks
            )
        } catch {
            $matchesLauncher = $false
        }

        if ($matchesLauncher) {
            $children = @(Get-ChildProcesses ([int]$entry.id))
            foreach ($child in $children) {
                if ([int]$child.parentId -ne [int]$entry.id) {
                    continue
                }

                if (-not (Test-ManagedChildProcess $child $entry.name)) {
                    continue
                }

                $childProcess = Get-Process -Id $child.id -ErrorAction SilentlyContinue
                if ($childProcess -and $childProcess.Path -eq $child.executablePath) {
                    Stop-Process -Id $childProcess.Id -Force -Confirm:$false -ErrorAction SilentlyContinue
                    Write-Info "Stopped child process for $($entry.name) (PID $($childProcess.Id))."
                }
            }
            $launcher = Get-Process -Id ([int]$entry.id) -ErrorAction SilentlyContinue
            if ($launcher) {
                $stillMatchesLauncher = $false
                try {
                    $stillMatchesLauncher = (
                        $launcher.Path -eq $entry.path -and
                        $launcher.StartTime.ToUniversalTime().Ticks -eq [long]$entry.startTimeTicks
                    )
                } catch {
                    $stillMatchesLauncher = $false
                }
                if ($stillMatchesLauncher) {
                    Stop-Process -Id $launcher.Id -Force -Confirm:$false -ErrorAction SilentlyContinue
                } else {
                    Write-Warning "Skipped PID $($entry.id): process identity changed during shutdown."
                    continue
                }
            }
            Write-Info "Stopped $($entry.name) (PID $($entry.id))."
        } else {
            Write-Warning "Skipped PID $($entry.id): process identity no longer matches the launcher record."
        }
    }
}

function Assert-PortFree([int]$Port) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($listener) {
        $process = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
        # Windows can briefly retain a stale TCP-table row after a crashed
        # worker has already exited. Treat that row as stale; a real process
        # will still make the subsequent bind fail with the useful OS error.
        if (-not $process) {
            Write-Warning "Ignoring stale listener row on port $Port (PID $($listener.OwningProcess) is no longer running)."
            return
        }
        throw "Port $Port is already in use by PID $($listener.OwningProcess) ($($process.ProcessName)). No existing process was stopped."
    }
}

function Invoke-Checked([string]$Executable, [string[]]$Arguments, [string]$WorkingDirectory) {
    Push-Location $WorkingDirectory
    try {
        & $Executable @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "$([IO.Path]::GetFileName($Executable)) failed with exit code $LASTEXITCODE."
        }
    } finally {
        Pop-Location
    }
}

function Invoke-PythonCode([string]$Code, [string]$WorkingDirectory) {
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Code))
    $wrapper = "import base64;exec(base64.b64decode('$encoded'))"
    Invoke-Checked $python @("-c", $wrapper) $WorkingDirectory
}

if ($Stop) {
    if (-not (Test-Path $stateFile)) {
        Write-Info "No production application processes were recorded."
        exit 0
    }
    $state = Get-Content -Raw -LiteralPath $stateFile | ConvertFrom-Json
    Stop-RecordedProcesses $state.processes
    Remove-Item -LiteralPath $stateFile -Force
    if (Test-Path $python) {
        Push-Location $backend
        try {
            & $python "manage.py" "rotate_sessions" "--settings=config.settings.prod" | Out-Host
        } catch {
            Write-Warning "Could not rotate sessions during stop: $($_.Exception.Message)"
        } finally {
            Pop-Location
        }
    }
    Write-Info "Production application processes stopped and portal sessions invalidated. PostgreSQL, Redis, and Cloudflared were left running."
    exit 0
}

if (-not (Test-Path $python)) {
    throw "Backend virtual environment not found. Create it and install backend/requirements.txt first."
}
if (-not (Test-Path $waitressRunner)) {
    throw "Waitress is missing. Run backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt."
}
$waitressImport = & $python -c "import waitress"
if ($LASTEXITCODE -ne 0) {
    throw "Waitress is missing. Run backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt."
}
if (-not (Test-Path $nextCli) -or -not (Test-Path (Join-Path $frontend "node_modules"))) {
    throw "Frontend dependencies are missing. Run npm ci in the frontend directory first."
}
$node = (Get-Command node.exe -ErrorAction SilentlyContinue).Source
$npm = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source
$curl = (Get-Command curl.exe -ErrorAction SilentlyContinue).Source
if (-not $node -or -not $npm -or -not $curl) {
    throw "node.exe, npm.cmd, and curl.exe must be available on PATH."
}

if (Test-Path $stateFile) {
    throw "Production process state already exists. Use .\start-production.ps1 -Stop before starting again."
}

$env:DJANGO_SETTINGS_MODULE = "config.settings.prod"
$env:REDIS_CACHE_URL = "redis://127.0.0.1:6379/2"
$env:CELERY_BROKER_URL = "redis://127.0.0.1:6379/0"
$env:CELERY_RESULT_BACKEND = "redis://127.0.0.1:6379/1"
$env:CELERY_WORKER_ENABLE_REMOTE_CONTROL = "False"
$env:API_URL = "http://127.0.0.1:8000"
$env:NODE_ENV = "production"
$env:WINDOWS_BACKEND_WORKERS = "4"

$postgres = Get-Service |
    Where-Object { $_.Name -match "^postgresql-x64-" -and $_.Status -eq "Running" } |
    Select-Object -First 1
$redisService = Get-Service |
    Where-Object { $_.Name -match "^(redis|memurai)$" -and $_.Status -eq "Running" } |
    Select-Object -First 1
if (-not $postgres) { throw "A running PostgreSQL Windows service is required." }
if (-not $redisService) { throw "A running Redis or Memurai Windows service is required." }

$siteKeyCheck = @'
from pathlib import Path
root = Path.cwd()
def read_values(paths):
    values = {}
    for path in paths:
        if not path.exists():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values.setdefault(key.strip(), value.strip().strip("\"").strip("'"))
    return values
frontend = read_values([root / "frontend/.env.local", root / "frontend/.env"])
backend = read_values([root / "backend/.env.local", root / "backend/.env"])
site_key = frontend.get("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "")
backend_site_key = backend.get("TURNSTILE_SITE_KEY", "")
test_key = "1x00000000000000000000AA"
if not site_key or site_key == test_key or site_key != backend_site_key:
    raise SystemExit("Production frontend and backend Turnstile Site Keys must be configured, real, and identical.")
allowed_hosts = {host.strip() for host in backend.get("ALLOWED_HOSTS", "").split(",")}
if not {"api.oshitech.in", "127.0.0.1"}.issubset(allowed_hosts):
    raise SystemExit("Production ALLOWED_HOSTS must include the API hostname and the loopback rewrite origin.")
print("Production Turnstile Site Keys are configured and match.")
print("Production API and loopback hosts are allowed.")
'@
Invoke-PythonCode $siteKeyCheck $root

Invoke-Checked $python @("manage.py", "check", "--settings=config.settings.prod") $backend
Invoke-Checked $python @("manage.py", "migrate", "--check", "--settings=config.settings.prod") $backend
$redisCheck = @'
from redis import Redis
assert Redis.from_url("redis://127.0.0.1:6379/2", socket_connect_timeout=3).ping()
print("Redis connectivity verified.")
'@
Invoke-PythonCode $redisCheck $backend

Assert-PortFree 3000
Assert-PortFree 8000
if ($CheckOnly) {
    Write-Info "Production settings, database migrations, Turnstile keys, Redis, and application ports are ready."
    exit 0
}

Invoke-Checked $npm @("run", "build") $frontend

Assert-PortFree 3000
Assert-PortFree 8000
New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$managed = @()
$logs = @{
    backendOut = Join-Path $logDir "backend.stdout.log"
    backendErr = Join-Path $logDir "backend.stderr.log"
    frontendOut = Join-Path $logDir "frontend.stdout.log"
    frontendErr = Join-Path $logDir "frontend.stderr.log"
    celeryOut = Join-Path $logDir "celery.stdout.log"
    celeryErr = Join-Path $logDir "celery.stderr.log"
    beatOut = Join-Path $logDir "beat.stdout.log"
    beatErr = Join-Path $logDir "beat.stderr.log"
}

try {
    Invoke-Checked $python @("manage.py", "rotate_sessions", "--settings=config.settings.prod") $backend
    $backendProcess = Start-Process -FilePath $python `
        -ArgumentList @($waitressRunner) `
        -WorkingDirectory $backend `
        -RedirectStandardOutput $logs.backendOut `
        -RedirectStandardError $logs.backendErr `
        -PassThru
    $managed += Get-ProcessRecord $backendProcess "Django/Waitress"
    Save-ProcessState $managed

    $frontendProcess = Start-Process -FilePath $node `
        -ArgumentList @($nextCli, "start", "--hostname", "127.0.0.1", "--port", "3000") `
        -WorkingDirectory $frontend `
        -RedirectStandardOutput $logs.frontendOut `
        -RedirectStandardError $logs.frontendErr `
        -PassThru
    $managed += Get-ProcessRecord $frontendProcess "Next.js production"
    Save-ProcessState $managed

    $celeryProcess = Start-Process -FilePath $python `
        -ArgumentList @("-m", "celery", "-A", "config", "worker", "--loglevel=INFO", "--pool=solo", "--without-mingle", "--without-gossip") `
        -WorkingDirectory $backend `
        -RedirectStandardOutput $logs.celeryOut `
        -RedirectStandardError $logs.celeryErr `
        -PassThru
    $managed += Get-ProcessRecord $celeryProcess "Celery worker"
    Save-ProcessState $managed

    $beatSchedule = Join-Path $stateDir "celerybeat-schedule"
    $beatScheduleArgument = '--schedule="{0}"' -f $beatSchedule
    $beatProcess = Start-Process -FilePath $python `
        -ArgumentList @("-m", "celery", "-A", "config", "beat", "--loglevel=INFO", $beatScheduleArgument) `
        -WorkingDirectory $backend `
        -RedirectStandardOutput $logs.beatOut `
        -RedirectStandardError $logs.beatErr `
        -PassThru
    $managed += Get-ProcessRecord $beatProcess "Celery Beat"
    Save-ProcessState $managed

    $deadline = (Get-Date).AddSeconds(90)
    $backendReady = $false
    $frontendReady = $false
    while ((Get-Date) -lt $deadline -and (-not $backendReady -or -not $frontendReady)) {
        if (-not $backendReady) {
            & $curl --fail --silent --max-time 5 `
                --header "Host: api.oshitech.in" `
                --header "X-Forwarded-Proto: https" `
                "http://127.0.0.1:8000/api/health/" *> $null
            $backendReady = $LASTEXITCODE -eq 0
        }
        if (-not $frontendReady) {
            & $curl --fail --silent --max-time 5 "http://127.0.0.1:3000/" *> $null
            $frontendReady = $LASTEXITCODE -eq 0
        }
        if (-not $backendReady -or -not $frontendReady) { Start-Sleep -Seconds 2 }
    }
    if (-not $backendReady -or -not $frontendReady) {
        throw "Production readiness failed. Check service logs under $stateDir."
    }
    Write-Info "Production Django, Next.js, Celery worker, and Celery Beat are running on loopback."
    Write-Info "Cloudflare can reach the existing origins at oshitech.in:3000 and api.oshitech.in:8000."
    Write-Info "Service logs: $logDir"
    Write-Info "Process state: $stateDir"
} catch {
    Stop-RecordedProcesses $managed
    Remove-Item -LiteralPath $stateFile -Force -ErrorAction SilentlyContinue
    throw
}
