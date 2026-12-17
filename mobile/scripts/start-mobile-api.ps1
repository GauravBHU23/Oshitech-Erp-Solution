# Start only the existing loopback mobile API and HTTPS proxy. No migrations or web services.
[CmdletBinding()]
param([string]$Serial = 'emulator-5554')
$ErrorActionPreference = 'Stop'
$mobile = Split-Path -Parent $PSScriptRoot
$api = Join-Path (Split-Path -Parent $mobile) 'fast-backend'
$stack = Join-Path $env:LOCALAPPDATA 'Oshitech\local-stack'
$logs = Join-Path $mobile '.expo\mobile-api'
$python = Join-Path $api 'venv\Scripts\python.exe'
$proxy = Join-Path $stack 'bin\v3.8.0\traefik.exe'
$config = Join-Path $stack 'traefik\traefik.yml'
$adb = Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe'
foreach ($file in $python,$proxy,$config,$adb) {
    if (!(Test-Path -LiteralPath $file)) { throw "Missing local dependency $file" }
}
$bindings = Select-String -LiteralPath $config -Pattern '^\s*address:'
if ($bindings.Count -ne 2 -or ($bindings | Where-Object { $_.Line -notmatch '^\s*address:\s*"127\.0\.0\.1:(8080|8443)"\s*$' })) {
    throw 'Only the loopback development proxy is supported.'
}
New-Item -ItemType Directory -Force -Path $logs | Out-Null
function Start-MobileDependency($Name,$Exe,$Arguments,$Directory,$Port) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    if ($listener) {
        if ($listener.LocalAddress -ne '127.0.0.1') { throw "Unexpected listener on port $Port" }
        Write-Host "Port $Port in use. Checking the existing service."
        return
    }
    $process = Start-Process -WindowStyle Hidden -PassThru -FilePath $Exe -ArgumentList $Arguments -WorkingDirectory $Directory -RedirectStandardOutput "$logs\$Name.out.log" -RedirectStandardError "$logs\$Name.err.log"
    Write-Host "Started $Name ($($process.Id))"
}
# Limit these values to the API child process. Use the project's local-stack development settings.
& {
    $previous = @{}
    $localSettings = @{
        DEBUG='False'; ALLOWED_HOSTS='localhost,127.0.0.1'; SITE_URL='https://localhost:8443'
        CORS_ALLOWED_ORIGINS='https://localhost:8443,https://127.0.0.1:8443'
        CSRF_TRUSTED_ORIGINS='https://localhost:8443,https://127.0.0.1:8443'
        AUTH_COOKIE_SECURE='True'; AUTH_COOKIE_DOMAIN=''; CSRF_COOKIE_DOMAIN=''
        AUTH_COOKIE_ACCESS='__Host-oshitech_access'; AUTH_COOKIE_REFRESH='__Secure-oshitech_refresh'
        AUTH_COOKIE_SAMESITE='Lax'; AUTH_REFRESH_COOKIE_PATH='/api/v1/auth/'
        REDIS_CACHE_URL='redis://localhost:6379/2'; DATABASE_URL=''; POOLED_DATABASE_URL=''
        # Cloudflare's published test pair, same as start-local.ps1. Never use on a public host.
        TURNSTILE_SITE_KEY='1x00000000000000000000AA'; TURNSTILE_SECRET_KEY='1x0000000000000000000000000000000AA'
    }
    try {
        foreach ($key in $localSettings.Keys) {
            $previous[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
            [Environment]::SetEnvironmentVariable($key,$localSettings[$key],'Process')
        }
        Start-MobileDependency 'fastapi' $python '-u -m uvicorn app.main:app --host 127.0.0.1 --port 8001' $api 8001
    } finally {
        foreach ($key in $previous.Keys) { [Environment]::SetEnvironmentVariable($key,$previous[$key],'Process') }
    }
}
Start-MobileDependency 'traefik' $proxy ('--configFile "' + $config + '"') (Split-Path $config) 8443
& $adb -s $Serial reverse tcp:8443 tcp:8443
if ($LASTEXITCODE -ne 0) { throw 'Could not connect the selected Android emulator.' }
for ($i=0; $i -lt 30; $i++) {
    $result = & node.exe -e "const req=require('node:https').get('https://localhost:8443/fast-api/api/health/',{family:4,ca:require('node:fs').readFileSync(process.argv[1]),timeout:3000},r=>{console.log(r.statusCode);r.resume()});req.on('timeout',()=>req.destroy());req.on('error',()=>console.log('unavailable'))" "$stack\certs\local-ca.pem"
    if ($result -eq '200') { Write-Host "Mobile API ready over HTTPS on localhost:8443"; return }
    Start-Sleep -Seconds 1
}
throw "Mobile API health returned $result. Check $logs"
