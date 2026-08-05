<#
.SYNOPSIS
    Runs the Seventh Sense test suite and linters across all modules.
.DESCRIPTION
    Currently covers the ML platform (apps/windows-control-surface/backend
    pytest + ruff, apps/windows-control-surface dashboard typecheck + build
    + eslint). Extended as other modules (firmware, other apps) gain tests.
#>

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "apps\windows-control-surface\backend"
$dashboard = Join-Path $root "apps\windows-control-surface"

Write-Host "== Backend: ruff ==" -ForegroundColor Cyan
Push-Location $backend
& ".venv\Scripts\python.exe" -m ruff check .
Write-Host "== Backend: pytest ==" -ForegroundColor Cyan
& ".venv\Scripts\python.exe" -m pytest -q
Pop-Location

Write-Host "== Dashboard: typecheck ==" -ForegroundColor Cyan
Push-Location $dashboard
npx tsc -b --noEmit
Write-Host "== Dashboard: eslint ==" -ForegroundColor Cyan
npx eslint . --ext .ts,.tsx
Write-Host "== Dashboard: build ==" -ForegroundColor Cyan
npm run build
Pop-Location

Write-Host "== All checks passed ==" -ForegroundColor Green
