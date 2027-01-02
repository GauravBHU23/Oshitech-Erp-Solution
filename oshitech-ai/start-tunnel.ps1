# Expose local Oshitech AI Service (no Docker) via Cloudflare Tunnel
param(
    [string]$TunnelName = "oshitech-ai"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] cloudflared is not installed." -ForegroundColor Red
    Write-Host "Install it with: winget install --id Cloudflare.cloudflared" -ForegroundColor Yellow
    exit 1
}

Write-Host "[START] Running Cloudflare Tunnel: $TunnelName" -ForegroundColor Cyan
cloudflared tunnel run $TunnelName
