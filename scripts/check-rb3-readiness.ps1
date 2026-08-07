<#
.SYNOPSIS
    Check real RB3 Gen 2 Vision Kit hardware readiness.
    Reports local readiness and optionally probes a network-connected RB3.
.DESCRIPTION
    Without -DeviceHost, this script reports the repository's current
    capability state. With -DeviceHost, it also verifies TCP/SSH access and
    inspects the target for the Qualcomm camera and GStreamer tooling used by
    the official RB3 Gen 2 Linux multimedia workflow.
#>

[CmdletBinding()]
param(
    [string]$DeviceHost,
    [string]$DeviceUser = "ubuntu",
    [string]$AdbSerial,
    [string]$AdbPath,
    [ValidateRange(1, 65535)]
    [int]$SshPort = 22,
    [switch]$InteractiveSsh
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "apps\windows-control-surface\backend"
$Python = Join-Path $BackendDir ".venv\Scripts\python.exe"
$CapabilityMode = if ([string]::IsNullOrWhiteSpace($AdbSerial)) { "stub" } else { "usb_adb_live" }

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
sys.path.insert(0, r'$(Join-Path $Root "apps\rb3-vision-context")')
import json
if r'$CapabilityMode' == 'usb_adb_live':
    from src.capabilities import ADB_LIVE_CAPABILITIES
    report = {
        'mode': 'usb_adb_live',
        'capabilities': [item.model_dump() for item in ADB_LIVE_CAPABILITIES],
    }
else:
    from src.real_rb3_adapter_stub import RealRb3AdapterStub
    report = RealRb3AdapterStub().readiness_report()
print(json.dumps(report, indent=2))
"@
if ($LASTEXITCODE -ne 0) {
    Write-Host "  [FAIL] Repository capability report failed." -ForegroundColor Red
    exit 1
}

Write-Host ""
if (-not [string]::IsNullOrWhiteSpace($AdbSerial)) {
    if ([string]::IsNullOrWhiteSpace($AdbPath)) {
        $AdbCommand = Get-Command adb.exe -ErrorAction SilentlyContinue
        if ($AdbCommand) {
            $AdbPath = $AdbCommand.Source
        } elseif ($env:LOCALAPPDATA) {
            $AdbPath = Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\adb.exe"
        }
    }
    if ([string]::IsNullOrWhiteSpace($AdbPath) -or -not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
        Write-Host "  [FAIL] adb.exe was not found; pass -AdbPath." -ForegroundColor Red
        exit 2
    }
    Write-Host "Probing USB ADB target $AdbSerial ..." -ForegroundColor Cyan
    & $AdbPath -s $AdbSerial get-state
    if ($LASTEXITCODE -ne 0) { exit 3 }
    $AdbProbe = @'
printf "machine="; tr -d '\000' </proc/device-tree/model 2>/dev/null; echo
printf "os="; . /etc/os-release; echo "${PRETTY_NAME:-unknown}"
command -v gst-launch-1.0 >/dev/null && echo "gstreamer=available" || echo "gstreamer=missing"
gst-inspect-1.0 qtiqmmfsrc >/dev/null 2>&1 && echo "qtiqmmfsrc=available" || echo "qtiqmmfsrc=missing"
command -v qnn-net-run >/dev/null && echo "qnn_net_run=available" || echo "qnn_net_run=missing"
test -e /dev/video0 && echo "camera0=available" || echo "camera0=missing"
test -f /data/seventh-sense-rb3/rb3_device_agent.py && echo "live_agent=deployed" || echo "live_agent=missing"
test -f /data/seventh-sense-rb3/models/hrnet_pose_quantized.tflite && echo "pose_model=deployed" || echo "pose_model=missing"
'@
    & $AdbPath -s $AdbSerial shell $AdbProbe
    if ($LASTEXITCODE -ne 0) { exit 4 }
    Write-Host "  [PASS] RB3 USB ADB capability probe completed." -ForegroundColor Green
    Write-Host ""
    exit 0
}

if ([string]::IsNullOrWhiteSpace($DeviceHost)) {
    Write-Host "No device host supplied; real-device network and camera checks were skipped." -ForegroundColor Yellow
    Write-Host "After the RB3 is online, run:" -ForegroundColor Yellow
    Write-Host "  .\scripts\check-rb3-readiness.ps1 -AdbSerial <ADB-SERIAL>" -ForegroundColor Cyan
    Write-Host "  .\scripts\check-rb3-readiness.ps1 -DeviceHost <RB3-IP> -InteractiveSsh" -ForegroundColor Cyan
    Write-Host ""
    exit 0
}

Write-Host "Checking RB3 network endpoint $DeviceHost`:$SshPort ..." -ForegroundColor Cyan
$SshReachable = Test-NetConnection `
    -ComputerName $DeviceHost `
    -Port $SshPort `
    -InformationLevel Quiet `
    -WarningAction SilentlyContinue

if (-not $SshReachable) {
    Write-Host "  [FAIL] SSH is not reachable at $DeviceHost`:$SshPort." -ForegroundColor Red
    Write-Host "  Confirm 12 V power, Ethernet/Wi-Fi, boot completion, and the device IP." -ForegroundColor Yellow
    exit 2
}

Write-Host "  [PASS] SSH port is reachable." -ForegroundColor Green

$Ssh = Get-Command ssh.exe -ErrorAction SilentlyContinue
if (-not $Ssh) {
    Write-Host "  [FAIL] Windows OpenSSH client (ssh.exe) was not found." -ForegroundColor Red
    exit 3
}

$RemoteProbe = @'
set -u
echo "RB3_PROBE_BEGIN"
printf "hostname="; hostname 2>/dev/null || true
printf "kernel="; uname -srmo 2>/dev/null || true
if [ -r /etc/os-release ]; then
    printf "os="
    . /etc/os-release
    echo "${PRETTY_NAME:-unknown}"
fi
printf "machine="
tr -d '\000' </proc/device-tree/model 2>/dev/null || echo "unknown"
echo
if command -v gst-launch-1.0 >/dev/null 2>&1; then
    echo "gstreamer=available"
    gst-launch-1.0 --version 2>/dev/null | head -n 1 || true
else
    echo "gstreamer=missing"
fi
if command -v gst-inspect-1.0 >/dev/null 2>&1 && gst-inspect-1.0 qtiqmmfsrc >/dev/null 2>&1; then
    echo "qtiqmmfsrc=available"
else
    echo "qtiqmmfsrc=missing"
fi
printf "video_devices="
find /dev -maxdepth 1 -name 'video*' -print 2>/dev/null | paste -sd, -
if command -v qnn-net-run >/dev/null 2>&1; then
    echo "qnn_net_run=available"
else
    echo "qnn_net_run=missing"
fi
echo "RB3_PROBE_END"
'@

$SshArgs = @(
    "-p", $SshPort,
    "-o", "ConnectTimeout=8",
    "-o", "ServerAliveInterval=5",
    "-o", "ServerAliveCountMax=1"
)
if (-not $InteractiveSsh) {
    $SshArgs += @("-o", "BatchMode=yes")
}
$SshArgs += "$DeviceUser@$DeviceHost"
$SshArgs += $RemoteProbe

Write-Host ""
Write-Host "Running non-destructive remote capability probe as $DeviceUser ..." -ForegroundColor Cyan
& $Ssh.Source @SshArgs
$SshExitCode = $LASTEXITCODE
if ($SshExitCode -ne 0) {
    Write-Host ""
    Write-Host "  [FAIL] SSH authentication or remote probe failed (exit $SshExitCode)." -ForegroundColor Red
    if (-not $InteractiveSsh) {
        Write-Host "  Retry with -InteractiveSsh for first-login password authentication." -ForegroundColor Yellow
    }
    exit 4
}

Write-Host ""
Write-Host "  [PASS] RB3 SSH and remote capability probe completed." -ForegroundColor Green
Write-Host ""
