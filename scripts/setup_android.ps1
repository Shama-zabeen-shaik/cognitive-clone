<#
.SYNOPSIS
    Builds, installs, and configures the Cognitive Clone Android phone app
    on a connected device/emulator, then reports exactly what is and is not
    ready for a live phone <-> laptop session.
.DESCRIPTION
    Module 15 setup script. Every step here is safe to re-run. If zero or
    more than one device is connected, the script prints guidance and exits
    0 (not a failure) -- it never treats "no phone attached" as an error,
    per project convention (see CLAUDE.md-equivalent instructions for this
    repo's Android module).

    This script NEVER claims a protected/special-access permission
    (notification listener access, usage access, battery optimization
    exemption) was granted unless it independently verified that state on
    the device. Those three require a human tap in Settings; the script
    opens the relevant Settings screen and reports "manual action required"
    until it can re-verify.
.PARAMETER Serial
    ADB device serial to target. Required only when more than one device is
    attached; optional (auto-detected) when exactly one is attached.
.PARAMETER Port
    Loopback port used for both `adb reverse` and the backend base URL.
    Defaults to 8420 (this project's chosen port; see docs/protocol).
.PARAMETER SkipBuild
    Skip `gradlew :app:assembleDebug` and install whatever APK already
    exists at the default output path (or -ApkPath, if given).
.PARAMETER ApkPath
    Explicit path to a debug APK to install instead of building one.
.PARAMETER SkipPermissions
    Skip the pm grant / Settings-deep-link steps entirely (useful for a
    quick reinstall-only run).
#>

param(
    [string]$Serial = "",
    [int]$Port = 8420,
    [switch]$SkipBuild,
    [string]$ApkPath = "",
    [switch]$SkipPermissions,
    # When set, skips the USB-only steps (adb reverse port forwarding) and
    # prints Bluetooth pairing instructions instead. The APK is still built
    # and installed over USB if a device is connected; only the transport
    # configuration changes.
    [switch]$BluetoothMode
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$AndroidDir = Join-Path $Root "android"
$PackageId = "com.cognitiveclone.phone"
$NotificationListenerComponent = "$PackageId/$PackageId.core.sensing.environment.notifications.CognitiveCloneNotificationListenerService"
$DefaultApkPath = Join-Path $AndroidDir "app\build\outputs\apk\debug\app-debug.apk"

$report = [ordered]@{}

function Write-Section($title) {
    Write-Host ""
    Write-Host "== $title ==" -ForegroundColor Cyan
}

function Write-Ok($msg) { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "  [WARN] $msg" -ForegroundColor Yellow }
function Write-Fail($msg) { Write-Host "  [FAIL] $msg" -ForegroundColor Red }
function Write-Info($msg) { Write-Host "  $msg" }

function Test-CommandOnPath($name) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    return $null -ne $cmd
}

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

function Invoke-AdbShell {
    param([string]$ShellCommand, [switch]$IgnoreExitCode)
    return Invoke-Adb -AdbArgs (@("shell") + ($ShellCommand -split " ")) -IgnoreExitCode:$IgnoreExitCode
}

# --- 1. Prerequisite checks -------------------------------------------------
Write-Section "Checking prerequisites"

if (-not (Test-CommandOnPath "adb")) {
    Write-Fail "adb is not on PATH. Install Android SDK Platform-Tools and add it to PATH."
    exit 1
}
Write-Ok "adb found: $((Get-Command adb).Source)"
$report["adb"] = "found"

if (-not (Test-CommandOnPath "java")) {
    Write-Warn "java is not on PATH. gradlew will fail unless JAVA_HOME is set correctly."
    $report["java"] = "not found on PATH"
} else {
    Write-Ok "java found: $((Get-Command java).Source)"
    $report["java"] = "found"
}

if (-not $env:ANDROID_HOME -and -not $env:ANDROID_SDK_ROOT) {
    Write-Warn "Neither ANDROID_HOME nor ANDROID_SDK_ROOT is set. gradlew will rely on android/local.properties instead."
    $report["android_sdk_env"] = "not set (relying on local.properties)"
} else {
    $sdkPath = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
    Write-Ok "Android SDK: $sdkPath"
    $report["android_sdk_env"] = $sdkPath
}

# --- 2. Device detection -----------------------------------------------------
Write-Section "Detecting devices"

$devicesRaw = & adb devices -l
$deviceLines = $devicesRaw | Select-Object -Skip 1 | Where-Object { $_.Trim() -ne "" }
$devices = @()
foreach ($line in $deviceLines) {
    $parts = $line -split "\s+"
    if ($parts.Length -ge 2) {
        $devices += [pscustomobject]@{ Serial = $parts[0]; State = $parts[1] }
    }
}

if ($devices.Count -eq 0) {
    Write-Info "No device or emulator is currently connected."
    Write-Info "This is not treated as a failure -- build/UI verification for this"
    Write-Info "session relied on unit tests and simulated clients, per project policy."
    Write-Info "Re-run this script once a device is attached (USB debugging enabled,"
    Write-Info "or 'adb connect <ip>:<port>' for Wi-Fi ADB) to install and configure it."
    exit 0
}

if ($devices.Count -gt 1 -and $Serial -eq "") {
    Write-Warn "Multiple devices are attached. Re-run with -Serial <id>:"
    foreach ($d in $devices) { Write-Info "  $($d.Serial)  ($($d.State))" }
    exit 0
}

if ($Serial -ne "") {
    $match = $devices | Where-Object { $_.Serial -eq $Serial }
    if (-not $match) {
        Write-Fail "No attached device matches -Serial '$Serial'. Attached: $($devices.Serial -join ', ')"
        exit 1
    }
} else {
    $Serial = $devices[0].Serial
}
$deviceState = ($devices | Where-Object { $_.Serial -eq $Serial })[0].State

if ($deviceState -ne "device") {
    Write-Warn "Device '$Serial' is in state '$deviceState', not 'device'."
    Write-Info "If this is 'unauthorized', accept the USB debugging prompt on the phone and re-run."
    exit 0
}
Write-Ok "Using device $Serial"
$report["device_serial"] = $Serial

$apiLevel = (Invoke-AdbShell "getprop ro.build.version.sdk").Trim()
$abi = (Invoke-AdbShell "getprop ro.product.cpu.abi").Trim()
Write-Info "API level $apiLevel, ABI $abi"
$report["device_api_level"] = $apiLevel

# --- 3. Build / install -------------------------------------------------------
Write-Section "Building and installing the debug APK"

$apkToInstall = $DefaultApkPath
if ($ApkPath -ne "") { $apkToInstall = $ApkPath }

if (-not $SkipBuild -and $ApkPath -eq "") {
    Push-Location $AndroidDir
    try {
        Write-Info "Running .\gradlew.bat :app:assembleDebug (this can take several minutes on a cold cache)..."
        & .\gradlew.bat ":app:assembleDebug"
        if ($LASTEXITCODE -ne 0) {
            Write-Fail "Gradle build failed with exit code $LASTEXITCODE."
            Pop-Location
            exit 1
        }
    } finally {
        Pop-Location
    }
    Write-Ok "Build succeeded."
}

if (-not (Test-Path $apkToInstall)) {
    Write-Fail "APK not found at $apkToInstall"
    exit 1
}

Invoke-Adb -AdbArgs @("install", "-r", $apkToInstall)
if ($LASTEXITCODE -ne 0) {
    Write-Fail "adb install failed."
    exit 1
}
Write-Ok "APK installed."
$report["apk_installed"] = $true

# --- 4. Port forwarding (USB mode) / Bluetooth instructions ------------------
if ($BluetoothMode) {
    Write-Section "Bluetooth mode — skipping adb reverse"
    Write-Info "Transport: Bluetooth Classic RFCOMM (no USB cable required after this setup)."
    Write-Info ""
    Write-Info "Steps to complete Bluetooth pairing:"
    Write-Info "  1. On the laptop: open Bluetooth settings and make sure the laptop is"
    Write-Info "     discoverable (or already paired with the phone)."
    Write-Info "  2. On the phone: open Bluetooth settings, scan, and pair with this laptop."
    Write-Info "  3. In the Cognitive Clone app on the phone: go to the Connection screen,"
    Write-Info "     tap 'Bluetooth' in the transport selector, then tap the laptop in the"
    Write-Info "     paired-device list."
    Write-Info "  4. On the laptop: set SEVENTH_SENSE_BLUETOOTH_ENABLED=true in"
    Write-Info "     apps\windows-control-surface\backend\.env and restart the backend."
    Write-Info "     The backend will log the RFCOMM port and service UUID on startup."
    Write-Info "  5. Install pybluez2 if not already present:"
    Write-Info "     apps\windows-control-surface\backend\.venv\Scripts\pip install pybluez2"
    Write-Info ""

    # Check whether the backend reports the BT bridge as running.
    $backendBase = "http://127.0.0.1:$Port"
    try {
        $btStatus = Invoke-RestMethod -Uri "$backendBase/api/v1/devices/bluetooth/status" -Method Get -TimeoutSec 3
        if ($btStatus.enabled -eq $true) {
            Write-Ok "Bluetooth bridge is running on the laptop backend."
            $report["bluetooth_bridge"] = "running"
        } else {
            Write-Warn "Backend is reachable but Bluetooth bridge is NOT enabled. Set SEVENTH_SENSE_BLUETOOTH_ENABLED=true and restart."
            $report["bluetooth_bridge"] = "disabled"
        }
    } catch {
        Write-Info "Could not reach the backend at $backendBase — is it running? Start it first, then re-run this check."
        $report["bluetooth_bridge"] = "backend_unreachable"
    }
    $report["adb_reverse"] = "skipped_bluetooth_mode"
} else {
    Write-Section "Configuring adb reverse tcp:$Port"

    Invoke-Adb -AdbArgs @("reverse", "tcp:$Port", "tcp:$Port")
    $reverseList = Invoke-Adb -AdbArgs @("reverse", "--list")
    if ($reverseList -match "tcp:$Port tcp:$Port") {
        Write-Ok "adb reverse tcp:$Port tcp:$Port is active."
        $report["adb_reverse"] = "active"
    } else {
        Write-Warn "Could not confirm adb reverse tcp:$Port is active. Output: $reverseList"
        $report["adb_reverse"] = "unconfirmed"
    }
}

# --- 5. Permissions --------------------------------------------------------
if (-not $SkipPermissions) {
    Write-Section "Granting normal runtime permissions via pm grant"

    $grantable = @(
        "android.permission.ACTIVITY_RECOGNITION",
        "android.permission.POST_NOTIFICATIONS",
        "android.permission.ACCESS_FINE_LOCATION",
        "android.permission.ACCESS_COARSE_LOCATION"
    )
    $grantResults = @{}
    foreach ($perm in $grantable) {
        $out = Invoke-AdbShell "pm grant $PackageId $perm" -IgnoreExitCode
        Start-Sleep -Milliseconds 200
        $checkOut = Invoke-AdbShell "dumpsys package $PackageId" -IgnoreExitCode
        $granted = $false
        if ($checkOut -match [regex]::Escape($perm) + ".*?granted=true") { $granted = $true }
        if ($granted) {
            Write-Ok "$perm granted"
        } else {
            Write-Info "$perm not confirmed granted (may not apply at this API level, or manifest doesn't declare it here) -- treating as not-yet-granted, not claiming success"
        }
        $grantResults[$perm] = $granted
    }
    $report["runtime_permissions"] = $grantResults

    Write-Section "Checking special access (cannot be granted via ADB -- verifying only)"

    $enabledListeners = (Invoke-AdbShell "settings get secure enabled_notification_listeners").Trim()
    $notifGranted = $enabledListeners -like "*$NotificationListenerComponent*"
    if ($notifGranted) {
        Write-Ok "Notification listener access is enabled."
    } else {
        Write-Info "Notification listener access is NOT enabled. Opening Settings..."
        Invoke-AdbShell "am start -a android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS" -IgnoreExitCode | Out-Null
        Write-Warn "Manual action required: enable 'Cognitive Clone' in the list that just opened on the device."
    }
    $report["notification_listener_access"] = $notifGranted

    $usageAccessOut = Invoke-AdbShell "appops get $PackageId android:get_usage_stats" -IgnoreExitCode
    $usageGranted = $usageAccessOut -match "allow"
    if ($usageGranted) {
        Write-Ok "Usage access is granted."
    } else {
        Write-Info "Usage access is NOT granted. Opening Settings..."
        Invoke-AdbShell "am start -a android.settings.ACTION_USAGE_ACCESS_SETTINGS -d package:$PackageId" -IgnoreExitCode | Out-Null
        Write-Warn "Manual action required: find 'Cognitive Clone' and enable usage access on the device (deep link is best-effort; not all OEM skins land on the right screen)."
    }
    $report["usage_access"] = $usageGranted

    $whitelist = Invoke-AdbShell "dumpsys deviceidle whitelist" -IgnoreExitCode
    $batteryExempt = $whitelist -match [regex]::Escape($PackageId)
    if ($batteryExempt) {
        Write-Ok "Battery optimization exemption is granted."
    } else {
        Write-Info "Battery optimization exemption is NOT granted. Opening the system dialog..."
        Invoke-AdbShell "am start -a android.settings.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS -d package:$PackageId" -IgnoreExitCode | Out-Null
        Write-Warn "Manual action required: tap 'Allow' on the dialog that just opened on the device."
    }
    $report["battery_optimization_exempt"] = $batteryExempt
} else {
    Write-Section "Skipping permission grant/check (-SkipPermissions)"
}

# --- 6. Start the app and the sensing session -------------------------------
Write-Section "Starting the app"

Invoke-AdbShell "monkey -p $PackageId -c android.intent.category.LAUNCHER 1" -IgnoreExitCode | Out-Null
Start-Sleep -Seconds 2

$pid1 = (Invoke-AdbShell "pidof $PackageId" -IgnoreExitCode).Trim()
if ($pid1 -ne "") {
    Write-Ok "App process is running (pid $pid1)."
    $report["app_running"] = $true
} else {
    Write-Warn "Could not confirm the app process is running."
    $report["app_running"] = $false
}

Write-Info "Starting the sensing session via the dev deep link..."
Invoke-AdbShell "am start -a android.intent.action.VIEW -d cognitiveclone://dev/start-sensing $PackageId" -IgnoreExitCode | Out-Null
$report["sensing_session_start_requested"] = $true

# --- 7. Confirm registration with the laptop, if the backend is reachable ---
Write-Section "Checking registration with the laptop backend"

$registered = $false
$backendBase = "http://127.0.0.1:$Port"
try {
    for ($i = 0; $i -lt 5; $i++) {
        $resp = Invoke-RestMethod -Uri "$backendBase/api/v1/devices/phone/state" -Method Get -TimeoutSec 3
        if ($resp.connected -eq $true) { $registered = $true; break }
        Start-Sleep -Seconds 2
    }
} catch {
    Write-Warn "Could not reach the backend at $backendBase -- is it running? (see scripts/run-demo.ps1)"
}

if ($registered) {
    Write-Ok "Phone is registered and connected to the laptop backend."
} else {
    Write-Info "Phone is not (yet) showing as connected. This can mean: the backend isn't running, the app hasn't finished pairing/onboarding, or the deep link fired before Compose finished composing -- check the app's Connection screen on the device."
}
$report["registered_with_backend"] = $registered

# --- 8. Readiness report -----------------------------------------------------
Write-Section "Readiness report"
foreach ($key in $report.Keys) {
    $value = $report[$key]
    if ($value -is [hashtable]) {
        Write-Info "${key}:"
        foreach ($k2 in $value.Keys) { Write-Info "  $k2 = $($value[$k2])" }
    } else {
        Write-Info "${key} = $value"
    }
}

Write-Host ""
Write-Host "Done. Any 'Manual action required' lines above need a tap on the device before that capability will report operational." -ForegroundColor Cyan
