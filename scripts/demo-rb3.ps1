<#
.SYNOPSIS
    One-command mock RB3 Gen 2 Vision Kit demo for Seventh Sense.
    Connects a simulated RB3 device to the running backend and runs
    a deterministic scenario end-to-end.
.DESCRIPTION
    Requires the backend to be running:
        cd apps\windows-control-surface\backend
        .venv\Scripts\python.exe -m app.cli serve

    All output is clearly labeled [SIMULATED]. Physical RB3 device NOT
    connected. No raw frames are ever captured, stored, or transmitted —
    see apps/rb3-vision-context/docs/privacy-model.md.
.PARAMETER Scenario
    Mock scenario to run. Default: rising_slouch_low_light
    Use .\scripts\demo-rb3.ps1 list-scenarios to see all scenarios.
.PARAMETER BackendUrl
    Backend WebSocket URL. Default: ws://127.0.0.1:8420/api/v1/devices/rb3/ws
.PARAMETER DeviceId
    RB3 device ID. Default: rb3-vision-demo
.PARAMETER Seed
    Random seed for deterministic output. Default: 42
#>

param(
    [string]$Scenario = "rising_slouch_low_light",
    [string]$BackendUrl = "ws://127.0.0.1:8420/api/v1/devices/rb3/ws",
    [string]$DeviceId = "rb3-vision-demo",
    [int]$Seed = 42
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "apps\windows-control-surface\backend"
$Python = Join-Path $BackendDir ".venv\Scripts\python.exe"

Write-Host ""
Write-Host "=== Seventh Sense - RB3 Vision Kit Mock Demo ===" -ForegroundColor Cyan
Write-Host "  Scenario : $Scenario" -ForegroundColor Yellow
Write-Host "  Backend  : $BackendUrl" -ForegroundColor Yellow
Write-Host "  Device ID: $DeviceId" -ForegroundColor Yellow
Write-Host "  Source   : [SIMULATED] - physical RB3 device NOT connected" -ForegroundColor Blue
Write-Host "  Privacy  : no raw frames are ever captured, stored, or transmitted" -ForegroundColor Blue
Write-Host ""

try {
    $state = Invoke-RestMethod -Uri "http://127.0.0.1:8420/api/v1/devices/rb3/state" -Method Get -TimeoutSec 3
    Write-Host "  Backend: reachable (RB3 connected: $($state.connected))" -ForegroundColor Green
} catch {
    Write-Host "  [WARN] Backend not reachable at http://127.0.0.1:8420" -ForegroundColor Yellow
    Write-Host "  Start it first: cd apps\windows-control-surface\backend ; .venv\Scripts\python.exe -m app.cli serve" -ForegroundColor Yellow
    Write-Host ""
}

if (-not (Test-Path $Python)) {
    Write-Host "  [FAIL] Python venv not found at $Python" -ForegroundColor Red
    Write-Host "  Run .\scripts\setup-dev.ps1 first." -ForegroundColor Red
    exit 1
}

Write-Host "  Running scenario: $Scenario ..." -ForegroundColor Cyan
Write-Host "  Watch the dashboard at http://localhost:5173/#/rb3" -ForegroundColor Cyan
Write-Host ""

& $Python -c @"
import sys, os
sys.path.insert(0, r'$BackendDir')
sys.path.insert(0, r'$(Join-Path $Root "apps\rb3-vision-context\src")')
import asyncio
from mock_rb3_stream import MockRb3Stream
import json

stream = MockRb3Stream(
    device_id='$DeviceId',
    device_name='RB3 Gen 2 Vision Kit Mock',
    backend_url='$BackendUrl',
    seed=$Seed,
)
asyncio.run(stream.run_scenario('$Scenario'))
metrics = stream.metrics_summary()
print('\nPerformance metrics (measured, not claimed):')
print(json.dumps(metrics, indent=2))
"@

Write-Host ""
Write-Host "Demo complete. Check the dashboard RB3 Vision Kit page for results." -ForegroundColor Green
