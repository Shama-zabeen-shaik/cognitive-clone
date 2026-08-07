<#
.SYNOPSIS
    Deploy and run the physical RB3 Gen 2 scalar feature agent over USB ADB.
#>

[CmdletBinding()]
param(
    [string]$Serial,
    [string]$AdbPath,
    [string]$BackendUrl = "ws://127.0.0.1:8420/api/v1/devices/rb3/ws",
    [string]$DeviceId = "rb3gen2-live",
    [ValidateSet(0, 1)]
    [int]$Camera = 0,
    [ValidateRange(0.25, 60.0)]
    [double]$Interval = 1.0,
    [ValidateRange(0, 1000000)]
    [int]$MaxEvents = 0,
    [switch]$NoPose
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Rb3Dir = Join-Path $Root "apps\rb3-vision-context"
$Python = Join-Path $Root "apps\windows-control-surface\backend\.venv\Scripts\python.exe"
$Agent = Join-Path $Rb3Dir "device\rb3_device_agent.py"
$Runtime = Join-Path $Rb3Dir ".runtime"

if ([string]::IsNullOrWhiteSpace($AdbPath)) {
    $AdbCommand = Get-Command adb.exe -ErrorAction SilentlyContinue
    if ($AdbCommand) {
        $AdbPath = $AdbCommand.Source
    } elseif ($env:LOCALAPPDATA) {
        $AdbPath = Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\adb.exe"
    }
}
if ([string]::IsNullOrWhiteSpace($AdbPath) -or -not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
    throw "adb.exe was not found. Install Android platform-tools or pass -AdbPath."
}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Backend Python environment is missing. Run .\scripts\setup-dev.ps1 first."
}
if (-not (Test-Path -LiteralPath $Agent -PathType Leaf)) {
    throw "RB3 device agent is missing: $Agent"
}

if ([string]::IsNullOrWhiteSpace($Serial)) {
    $Devices = @(& $AdbPath devices | Select-String '^\S+\s+device$' | ForEach-Object {
        ($_.Line -split '\s+')[0]
    })
    if ($Devices.Count -ne 1) {
        throw "Expected exactly one authorized ADB device, found $($Devices.Count). Pass -Serial explicitly."
    }
    $Serial = $Devices[0]
}

& $AdbPath -s $Serial get-state
if ($LASTEXITCODE -ne 0) { throw "ADB device '$Serial' is not ready." }

$RemoteRoot = "/data/seventh-sense-rb3"
& $AdbPath -s $Serial shell "mkdir -p $RemoteRoot/models $RemoteRoot/labels"
if ($LASTEXITCODE -ne 0) { throw "Could not create the RB3 runtime directory." }
& $AdbPath -s $Serial push $Agent "$RemoteRoot/rb3_device_agent.py"
if ($LASTEXITCODE -ne 0) { throw "Could not deploy the RB3 agent." }

if (-not $NoPose) {
    $Assets = @(
        @{ Local = Join-Path $Runtime "hrnet_pose_quantized.tflite"; Remote = "$RemoteRoot/models/hrnet_pose_quantized.tflite" },
        @{ Local = Join-Path $Runtime "hrnet_pose.json"; Remote = "$RemoteRoot/labels/hrnet_pose.json" },
        @{ Local = Join-Path $Runtime "hrnet_settings.json"; Remote = "$RemoteRoot/labels/hrnet_settings.json" }
    )
    foreach ($Asset in $Assets) {
        if (-not (Test-Path -LiteralPath $Asset.Local -PathType Leaf)) {
            throw "Required pose asset is missing: $($Asset.Local). See apps\rb3-vision-context\README.md."
        }
        & $AdbPath -s $Serial push $Asset.Local $Asset.Remote
        if ($LASTEXITCODE -ne 0) { throw "Could not deploy $($Asset.Local)." }
    }
}

$Arguments = @(
    "-m", "src.cli", "run-live",
    "--serial", $Serial,
    "--adb-path", $AdbPath,
    "--backend-url", $BackendUrl,
    "--device-id", $DeviceId,
    "--camera", $Camera,
    "--interval", $Interval,
    "--max-events", $MaxEvents
)
if ($NoPose) { $Arguments += "--no-pose" }

Push-Location $Rb3Dir
try {
    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) { throw "RB3 live adapter exited with code $LASTEXITCODE." }
} finally {
    Pop-Location
}
