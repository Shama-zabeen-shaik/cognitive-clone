<#
.SYNOPSIS
    Check real WRD6100 watch hardware readiness.
    Reports what is and is not verified for real hardware support.
.DESCRIPTION
    Real WRD6100 access is not configured until verified tooling is available.
    This script reports the current readiness state honestly.
#>

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "apps\windows-control-surface\backend"
$WatchAppDir = Join-Path $Root "apps\watch-ingestion"
$Python = Join-Path $BackendDir ".venv\Scripts\python.exe"

Write-Host ""
Write-Host "=== Watch Hardware Readiness Check ===" -ForegroundColor Cyan
Write-Host ""

if (-not (Test-Path $Python)) {
    Write-Host "  [FAIL] Python venv not found. Run .\scripts\setup-dev.ps1 first." -ForegroundColor Red
    exit 1
}

& $Python -c @"
import sys
sys.path.insert(0, r'$BackendDir')
sys.path.insert(0, r'$WatchAppDir')
import json
from src.real_watch_adapter_stub import RealWatchAdapterStub
stub = RealWatchAdapterStub()
report = stub.readiness_report()
print(json.dumps(report, indent=2))
"@

Write-Host ""
Write-Host "NOTE: Real WRD6100 access is not configured until verified tooling is available." -ForegroundColor Yellow
Write-Host "      Use .\scripts\demo-watch.ps1 for the simulated demo." -ForegroundColor Yellow
Write-Host ""
