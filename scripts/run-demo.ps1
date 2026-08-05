<#
.SYNOPSIS
    Runs Seventh Sense in demo mode: starts the backend, trains a baseline
    model on the synthetic sample dataset if none is registered yet, and
    starts a simulation scenario.
.DESCRIPTION
    Requires ./scripts/setup-dev.ps1 to have been run first. Starts the
    backend server in a new window; the dashboard is started separately
    (see README.md) since it's a foreground dev server.
.PARAMETER Scenario
    Simulation scenario key (default: rising_context_switch_overload).
    See apps/windows-control-surface/backend/configs/simulation_scenarios.yaml
    for the full list.
#>

param(
    [string]$Scenario = "rising_context_switch_overload"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "apps\windows-control-surface\backend"

Push-Location $backend
$python = ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Backend venv not found. Run .\scripts\setup-dev.ps1 first."
}

$samplePath = Join-Path $root "data\sample\demo_cognitive_state.csv"
Write-Host "== Validating sample dataset ==" -ForegroundColor Cyan
& $python -m app.cli validate-data --dataset-path $samplePath --adapter generic_canonical_csv

Write-Host "== Training baseline models on the sample dataset ==" -ForegroundColor Cyan
& $python -m app.cli train --dataset-path $samplePath --adapter generic_canonical_csv

Write-Host "== Starting backend server in a new window (Ctrl+C there to stop) ==" -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$backend'; .venv\Scripts\python.exe -m app.cli serve"
Start-Sleep -Seconds 3

Write-Host "== Running simulation scenario '$Scenario' (Ctrl+C to stop) ==" -ForegroundColor Cyan
Write-Host "Start the dashboard separately: cd apps\windows-control-surface; npm run dev" -ForegroundColor Yellow
& $python -m app.cli simulate --scenario $Scenario
Pop-Location
