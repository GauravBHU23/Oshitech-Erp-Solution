param([Parameter(Mandatory)][int]$Supervisor)
$ErrorActionPreference="Stop"
$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root 'runtime-logs\web-cluster'
$file = Join-Path $root 'runtime-logs\production-stack\services.json'
$candidate = Get-Content "$dir\candidate.json" -Raw | ConvertFrom-Json
$services = Get-Content $file -Raw | ConvertFrom-Json
$record = $services.processes | Where-Object name -eq 'Django/Waitress'
$expected = Join-Path $root 'backend\.venv\Scripts\python.exe'
foreach ($entry in @($record,$candidate)) {
    $p = Get-Process -Id $entry.id
    if ($p.Path -ne $expected -or $p.StartTime.ToUniversalTime().Ticks -ne $entry.startTimeTicks) {throw 'Process identity mismatch'}
}
$child = Get-CimInstance Win32_Process -Filter "ProcessId=$Supervisor"
if ($child.ParentProcessId -ne $candidate.id -or $child.CommandLine -notlike '*\backend\serve_production.py*') {throw 'Wrong supervisor'}
$status = Get-Content "$dir\$Supervisor\status.json" -Raw | ConvertFrom-Json
if ($status.port -ne 18100 -or $status.active.Count -lt 3 -or $status.ram_mb -lt 1024) {throw 'Cluster not ready'}
function Test-OshitechRoute([int]$Port) {
    $result = curl.exe -s --max-time 5 -H 'Host: api.oshitech.in' -H 'X-Forwarded-Proto: https' "http://127.0.0.1:$Port/api/ready/"
    return ($LASTEXITCODE -eq 0 -and ($result -match '"status":\s*"ready"'))
}
if (!(Test-OshitechRoute 18100)) {throw 'Candidate failed readiness'}
if ($record.id -eq $candidate.id) {throw 'Already active'}
$old = $record.id
$record.id = $candidate.id
$record.startTimeTicks = $candidate.startTimeTicks
$services | ConvertTo-Json -Depth 5 | Set-Content "$file.next" -Encoding UTF8
$bak = "$dir\previous-$Supervisor.json"
if (Test-Path $bak) {throw 'Activation already attempted'}
taskkill.exe /PID $old /T /F | Out-Null
if ($LASTEXITCODE) {throw 'Failed to stop previous API'}
[IO.File]::Replace("$file.next",$file,$bak)
New-Item -ItemType File -Path "$dir\$Supervisor\activate" | Out-Null
for ($i=0; $i -lt 15; $i++) {
    Start-Sleep -Seconds 1
    if (Test-OshitechRoute 8000) {
        Set-Content "$dir\enabled" "1"
        Set-Content "$dir\current" $Supervisor
        Write-Output "Production cluster ready on 8000"
        return
    }
}
$env:OSHI_CLUSTER="0"
& "$PSScriptRoot\release-web.ps1" -Service api
throw 'Cluster did not start, switched back to direct API'
