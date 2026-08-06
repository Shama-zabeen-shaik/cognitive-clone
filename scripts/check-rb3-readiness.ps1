<#
.SYNOPSIS
    Check real RB3 Gen 2 Vision Kit hardware readiness.
    Reports what is and is not verified for real hardware support.
.DESCRIPTION
    Real RB3 access is not configured until verified tooling is available.
    This script reports the current readiness state honestly.
#>

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "apps\windows-control-surface\backend"
$Python = Join-Path $BackendDir ".venv\Scripts\python.exe"

Write-Host ""
Write-Host "=== RB3 Gen 2 Vision Kit Hardware Readiness Check ===" -ForegroundColor Cyan
Write-Host ""

if (-not (Test-Path $Python)) {
    Write-Host "  [FAIL] Python venv not found. Run .\scripts\setup-dev.ps1 first." -ForegroundColor Red
    exit 1
}

& $Python -c @"
import sys
sys.path.insert(0, r'$BackendDir')
sys.path.insert(0, r'$(Join-Path $Root "apps\rb3-vision-context\src")')
import json
from real_rb3_adapter_stub import RealRb3AdapterStub
stub = RealRb3AdapterStub()
report = stub.readiness_report()
print(json.dumps(report, indent=2))
"@

Write-Host ""
Write-Host "NOTE: Real RB3 access is not configured until verified tooling is available." -ForegroundColor Yellow
Write-Host "      Use .\scripts\demo-rb3.ps1 for the simulated demo." -ForegroundColor Yellow
Write-Host ""
