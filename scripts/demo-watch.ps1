<#
.SYNOPSIS
    One-command mock watch demo for Seventh Sense.
    Connects a simulated WRD6100 watch to the running backend and runs
    a deterministic scenario end-to-end.
.DESCRIPTION
    Requires the backend to be running:
        cd apps\windows-control-surface\backend
        .venv\Scripts\python.exe -m app.cli serve

    All output is clearly labeled [SIMULATED]. Physical watch NOT connected.
    No diagnosis, no medical claims.
.PARAMETER Scenario
    Mock scenario to run. Default: rising_load_low_activity
    Use .\scripts\test-watch.ps1 list-scenarios to see all 18 scenarios.
.PARAMETER BackendUrl
    Backend WebSocket URL. Default: ws://127.0.0.1:8420/api/v1/devices/watch/ws
.PARAMETER DeviceId
    Watch device ID. Default: watch-wrd6100-demo
.PARAMETER Seed
    Random seed for deterministic output. Default: 42
#>

param(
    [string]$Scenario = "rising_load_low_activity",
    [string]$BackendUrl = "ws://127.0.0.1:8420/api/v1/devices/watch/ws",
    [string]$DeviceId = "watch-wrd6100-demo",
    [int]$Seed = 42
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "apps\windows-control-surface\backend"
$WatchAppDir = Join-Path $Root "apps\watch-ingestion"
$Python = Join-Path $BackendDir ".venv\Scripts\python.exe"

Write-Host ""
Write-Host "=== Seventh Sense - Watch Mock Demo ===" -ForegroundColor Cyan
Write-Host "  Scenario : $Scenario" -ForegroundColor Yellow
Write-Host "  Backend  : $BackendUrl" -ForegroundColor Yellow
Write-Host "  Device ID: $DeviceId" -ForegroundColor Yellow
Write-Host "  Source   : [SIMULATED] - physical watch NOT connected" -ForegroundColor Blue
Write-Host ""

# Check backend is reachable
try {
    $state = Invoke-RestMethod -Uri "http://127.0.0.1:8420/api/v1/devices/watch/state" -Method Get -TimeoutSec 3
    Write-Host "  Backend: reachable (watch connected: $($state.connected))" -ForegroundColor Green
} catch {
    Write-Host "  [WARN] Backend not reachable at http://127.0.0.1:8420" -ForegroundColor Yellow
    Write-Host "  Start it first: cd apps\windows-control-surface\backend ; .venv\Scripts\python.exe -m app.cli serve" -ForegroundColor Yellow
    Write-Host ""
}

# Check Python venv
if (-not (Test-Path $Python)) {
    Write-Host "  [FAIL] Python venv not found at $Python" -ForegroundColor Red
    Write-Host "  Run .\scripts\setup-dev.ps1 first." -ForegroundColor Red
    exit 1
}

Write-Host "  Running scenario: $Scenario ..." -ForegroundColor Cyan
Write-Host "  Watch the dashboard at http://localhost:5173/#/watch" -ForegroundColor Cyan
Write-Host ""

# Run the mock stream
& $Python -c @"
import sys, os
sys.path.insert(0, r'$BackendDir')
sys.path.insert(0, r'$WatchAppDir')
import asyncio
from src.mock_watch_stream import MockWatchStream
import json

stream = MockWatchStream(
    device_id='$DeviceId',
    device_name='WRD6100 Mock',
    backend_url='$BackendUrl',
    seed=$Seed,
)
asyncio.run(stream.run_scenario('$Scenario'))
metrics = stream.metrics_summary()
print('\nPerformance metrics (measured, not claimed):')
print(json.dumps(metrics, indent=2))
"@

Write-Host ""
Write-Host "Demo complete. Check the dashboard Watch Device page for results." -ForegroundColor Green
