# Start Oshitech AI Service on Windows WITHOUT Docker
param(
    [int]$Port = 8200,
    [string]$BindHost = "127.0.0.1",
    [switch]$Reload
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[INFO] Created .env from .env.example - update AI_SERVICE_API_KEY before exposing publicly." -ForegroundColor Yellow
}

# Pick local .venv first, otherwise reuse existing fast-backend venv, otherwise create .venv
$Python = $null
foreach ($cand in @(
    (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
    (Join-Path (Split-Path $PSScriptRoot -Parent) "fast-backend\venv\Scripts\python.exe")
)) {
    if (Test-Path $cand) {
        $Python = $cand
        break
    }
}

if (-not $Python) {
    Write-Host "[INFO] Creating virtual environment at .venv..." -ForegroundColor Cyan
    python -m venv .venv
    $Python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
    & $Python -m pip install -r requirements.txt
}

Write-Host "[OK] Using Python: $Python" -ForegroundColor Green

# Quick Ollama check (non-fatal - Cloudflare Workers AI fallback still works)
try {
    $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2
    Write-Host "[OK] Ollama detected on http://127.0.0.1:11434" -ForegroundColor Green
} catch {
    Write-Host "[WARN] Ollama not reachable on http://127.0.0.1:11434 (run 'ollama serve' or use Cloudflare fallback)." -ForegroundColor Yellow
}

$ArgsList = @("-m", "uvicorn", "app.main:app", "--host", $BindHost, "--port", "$Port")
if ($Reload) { $ArgsList += "--reload" }

Write-Host "[START] Oshitech AI Service -> http://${BindHost}:${Port} (Docs: /docs)" -ForegroundColor Cyan
Write-Host "[INFO] ERP backend order: Django PRIMARY (:8000) -> FastAPI fallback (:8001)" -ForegroundColor Cyan
& $Python @ArgsList
