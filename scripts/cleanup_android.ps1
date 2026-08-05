<#
.SYNOPSIS
    Reverses what setup_android.ps1 did on a connected device: stops the
    app, removes the adb reverse tunnel, and optionally revokes granted
    permissions and/or uninstalls the app.
.PARAMETER Serial
    ADB device serial to target. Required only when more than one device is
    attached.
.PARAMETER Port
    Loopback port to remove the adb reverse tunnel for. Defaults to 8420.
.PARAMETER Uninstall
    Also uninstall the app (adb uninstall). Off by default so repeated
    setup/cleanup cycles during development don't lose app-local state.
#>

param(
    [string]$Serial = "",
    [int]$Port = 8420,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$PackageId = "com.cognitiveclone.phone"

function Write-Ok($msg) { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "  [WARN] $msg" -ForegroundColor Yellow }
function Write-Info($msg) { Write-Host "  $msg" }

function Invoke-Adb {
    param([string[]]$AdbArgs, [switch]$IgnoreExitCode)
    $fullArgs = @()
    if ($script:Serial -ne "") { $fullArgs += @("-s", $script:Serial) }
    $fullArgs += $AdbArgs
    $out = & adb @fullArgs
    if (-not $IgnoreExitCode -and $LASTEXITCODE -ne 0) {
        Write-Warn "adb $($fullArgs -join ' ') exited $LASTEXITCODE"
    }
    return ($out -join "`n")
}

Write-Host "== Detecting devices ==" -ForegroundColor Cyan
$devicesRaw = & adb devices -l
$deviceLines = $devicesRaw | Select-Object -Skip 1 | Where-Object { $_.Trim() -ne "" }
$devices = @()
foreach ($line in $deviceLines) {
    $parts = $line -split "\s+"
    if ($parts.Length -ge 2) { $devices += [pscustomobject]@{ Serial = $parts[0]; State = $parts[1] } }
}

if ($devices.Count -eq 0) {
    Write-Info "No device connected -- nothing to clean up. Exiting."
    exit 0
}
if ($devices.Count -gt 1 -and $Serial -eq "") {
    Write-Warn "Multiple devices attached. Re-run with -Serial <id>:"
    foreach ($d in $devices) { Write-Info "  $($d.Serial)  ($($d.State))" }
    exit 0
}
if ($Serial -eq "") { $Serial = $devices[0].Serial }
Write-Ok "Using device $Serial"

Write-Host "== Stopping the app ==" -ForegroundColor Cyan
Invoke-Adb -AdbArgs @("shell", "am", "force-stop", $PackageId) -IgnoreExitCode | Out-Null
Write-Ok "app force-stopped (if it was running)"

Write-Host "== Removing adb reverse tcp:$Port ==" -ForegroundColor Cyan
Invoke-Adb -AdbArgs @("reverse", "--remove", "tcp:$Port") -IgnoreExitCode | Out-Null
Write-Ok "reverse tunnel removed (if it existed)"

Write-Host "== Revoking granted runtime permissions ==" -ForegroundColor Cyan
$grantable = @(
    "android.permission.ACTIVITY_RECOGNITION",
    "android.permission.POST_NOTIFICATIONS",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_COARSE_LOCATION"
)
foreach ($perm in $grantable) {
    Invoke-Adb -AdbArgs @("shell", "pm", "revoke", $PackageId, $perm) -IgnoreExitCode | Out-Null
}
Write-Ok "revoke attempted for: $($grantable -join ', ')"
Write-Info "Note: notification listener access, usage access, and battery optimization exemption were granted by hand in Settings and are not revoked by this script -- turn them off manually if desired."

if ($Uninstall) {
    Write-Host "== Uninstalling ==" -ForegroundColor Cyan
    Invoke-Adb -AdbArgs @("uninstall", $PackageId)
    Write-Ok "uninstalled $PackageId"
} else {
    Write-Info "App left installed (pass -Uninstall to remove it)."
}

Write-Host ""
Write-Host "Cleanup complete." -ForegroundColor Cyan
