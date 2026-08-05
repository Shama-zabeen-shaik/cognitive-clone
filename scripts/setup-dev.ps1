<#
.SYNOPSIS
    Sets up the local development environment for Seventh Sense's ML
    platform (backend API + dashboard).
.DESCRIPTION
    Creates a Python virtual environment for the backend, installs its
    dependencies, and installs the dashboard's npm dependencies. Idempotent:
    safe to re-run.
#>

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "apps\windows-control-surface\backend"
$dashboard = Join-Path $root "apps\windows-control-surface"

Write-Host "== Backend: creating venv and installing dependencies ==" -ForegroundColor Cyan
Push-Location $backend
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}
& ".venv\Scripts\python.exe" -m pip install --upgrade pip
& ".venv\Scripts\python.exe" -m pip install -e ".[dev]"
if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created backend/.env from .env.example." -ForegroundColor Yellow
}
Pop-Location

Write-Host "== Dashboard: installing npm dependencies ==" -ForegroundColor Cyan
Push-Location $dashboard
npm install
Pop-Location

Write-Host "== Done. See README.md for run commands. ==" -ForegroundColor Green
