#!/usr/bin/env bash
#
# Module 15 setup script (bash/macOS/Linux/WSL/git-bash counterpart to
# setup_android.ps1 -- keep the two in sync).
#
# Builds, installs, and configures the Cognitive Clone Android phone app on
# a connected device/emulator, then reports what is and isn't ready for a
# live phone <-> laptop session.
#
# Zero or multiple connected devices is NOT treated as a failure: the
# script prints guidance and exits 0.
#
# This script never claims a protected/special-access permission
# (notification listener access, usage access, battery optimization
# exemption) was granted unless it independently verified that state on
# the device. Those three require a human tap in Settings; the script opens
# the relevant Settings screen and reports "manual action required" until
# it can re-verify.
#
# Usage:
#   ./setup_android.sh [--serial SERIAL] [--port 8420] [--skip-build]
#                       [--apk-path PATH] [--skip-permissions]

set -euo pipefail

SERIAL=""
PORT=8420
SKIP_BUILD=0
APK_PATH=""
SKIP_PERMISSIONS=0

while [ $# -gt 0 ]; do
    case "$1" in
        --serial) SERIAL="$2"; shift 2 ;;
        --port) PORT="$2"; shift 2 ;;
        --skip-build) SKIP_BUILD=1; shift ;;
        --apk-path) APK_PATH="$2"; shift 2 ;;
        --skip-permissions) SKIP_PERMISSIONS=1; shift ;;
        *) echo "Unknown argument: $1" >&2; exit 1 ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ANDROID_DIR="$ROOT_DIR/android"
PACKAGE_ID="com.cognitiveclone.phone"
NOTIFICATION_LISTENER_COMPONENT="$PACKAGE_ID/$PACKAGE_ID.core.sensing.environment.notifications.CognitiveCloneNotificationListenerService"
DEFAULT_APK_PATH="$ANDROID_DIR/app/build/outputs/apk/debug/app-debug.apk"

ok()   { echo "  [OK] $*"; }
warn() { echo "  [WARN] $*"; }
info() { echo "  $*"; }
section() { echo ""; echo "== $* =="; }

adb_() {
    if [ -n "$SERIAL" ]; then
        adb -s "$SERIAL" "$@"
    else
        adb "$@"
    fi
}

adb_shell() {
    adb_ shell "$@"
}

section "Checking prerequisites"

if ! command -v adb >/dev/null 2>&1; then
    echo "  [FAIL] adb is not on PATH. Install Android SDK Platform-Tools and add it to PATH."
    exit 1
fi
ok "adb found: $(command -v adb)"

if ! command -v java >/dev/null 2>&1; then
    warn "java is not on PATH. gradlew will fail unless JAVA_HOME is set correctly."
else
    ok "java found: $(command -v java)"
fi

if [ -z "${ANDROID_HOME:-}" ] && [ -z "${ANDROID_SDK_ROOT:-}" ]; then
    warn "Neither ANDROID_HOME nor ANDROID_SDK_ROOT is set. gradlew will rely on android/local.properties instead."
else
    ok "Android SDK: ${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
fi

section "Detecting devices"

DEVICES_RAW="$(adb devices -l | tail -n +2 | sed '/^\s*$/d')"
DEVICE_COUNT=0
if [ -n "$DEVICES_RAW" ]; then
    DEVICE_COUNT="$(printf '%s\n' "$DEVICES_RAW" | wc -l | tr -d ' ')"
fi

if [ "$DEVICE_COUNT" -eq 0 ]; then
    info "No device or emulator is currently connected."
    info "This is not treated as a failure -- build/UI verification for this"
    info "session relied on unit tests and simulated clients, per project policy."
    info "Re-run this script once a device is attached (USB debugging enabled,"
    info "or 'adb connect <ip>:<port>' for Wi-Fi ADB) to install and configure it."
    exit 0
fi

if [ "$DEVICE_COUNT" -gt 1 ] && [ -z "$SERIAL" ]; then
    warn "Multiple devices are attached. Re-run with --serial <id>:"
    printf '%s\n' "$DEVICES_RAW" | while read -r line; do info "  $line"; done
    exit 0
fi

if [ -z "$SERIAL" ]; then
    SERIAL="$(printf '%s\n' "$DEVICES_RAW" | head -n1 | awk '{print $1}')"
fi
DEVICE_STATE="$(printf '%s\n' "$DEVICES_RAW" | awk -v s="$SERIAL" '$1==s{print $2}')"

if [ -z "$DEVICE_STATE" ]; then
    echo "  [FAIL] No attached device matches --serial '$SERIAL'."
    exit 1
fi
if [ "$DEVICE_STATE" != "device" ]; then
    warn "Device '$SERIAL' is in state '$DEVICE_STATE', not 'device'."
    info "If this is 'unauthorized', accept the USB debugging prompt on the phone and re-run."
    exit 0
fi
ok "Using device $SERIAL"

API_LEVEL="$(adb_shell getprop ro.build.version.sdk | tr -d '\r\n')"
ABI="$(adb_shell getprop ro.product.cpu.abi | tr -d '\r\n')"
info "API level $API_LEVEL, ABI $ABI"

section "Building and installing the debug APK"

APK_TO_INSTALL="$DEFAULT_APK_PATH"
if [ -n "$APK_PATH" ]; then APK_TO_INSTALL="$APK_PATH"; fi

if [ "$SKIP_BUILD" -eq 0 ] && [ -z "$APK_PATH" ]; then
    info "Running ./gradlew :app:assembleDebug (this can take several minutes on a cold cache)..."
    (cd "$ANDROID_DIR" && ./gradlew ":app:assembleDebug")
    ok "Build succeeded."
fi

if [ ! -f "$APK_TO_INSTALL" ]; then
    echo "  [FAIL] APK not found at $APK_TO_INSTALL"
    exit 1
fi

adb_ install -r "$APK_TO_INSTALL"
ok "APK installed."

section "Configuring adb reverse tcp:$PORT"

adb_ reverse "tcp:$PORT" "tcp:$PORT"
if adb_ reverse --list | grep -q "tcp:$PORT tcp:$PORT"; then
    ok "adb reverse tcp:$PORT tcp:$PORT is active."
else
    warn "Could not confirm adb reverse tcp:$PORT is active."
fi

if [ "$SKIP_PERMISSIONS" -eq 0 ]; then
    section "Granting normal runtime permissions via pm grant"

    for perm in \
        android.permission.ACTIVITY_RECOGNITION \
        android.permission.POST_NOTIFICATIONS \
        android.permission.ACCESS_FINE_LOCATION \
        android.permission.ACCESS_COARSE_LOCATION
    do
        adb_shell pm grant "$PACKAGE_ID" "$perm" >/dev/null 2>&1 || true
        sleep 0.2
        if adb_shell dumpsys package "$PACKAGE_ID" | grep -A1 "$perm" | grep -q "granted=true"; then
            ok "$perm granted"
        else
            info "$perm not confirmed granted (may not apply at this API level) -- not claiming success"
        fi
    done

    section "Checking special access (cannot be granted via ADB -- verifying only)"

    ENABLED_LISTENERS="$(adb_shell settings get secure enabled_notification_listeners || true)"
    if printf '%s' "$ENABLED_LISTENERS" | grep -q "$NOTIFICATION_LISTENER_COMPONENT"; then
        ok "Notification listener access is enabled."
    else
        info "Notification listener access is NOT enabled. Opening Settings..."
        adb_shell am start -a android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS >/dev/null 2>&1 || true
        warn "Manual action required: enable 'Cognitive Clone' in the list that just opened on the device."
    fi

    USAGE_ACCESS_OUT="$(adb_shell appops get "$PACKAGE_ID" android:get_usage_stats || true)"
    if printf '%s' "$USAGE_ACCESS_OUT" | grep -q "allow"; then
        ok "Usage access is granted."
    else
        info "Usage access is NOT granted. Opening Settings..."
        adb_shell am start -a android.settings.ACTION_USAGE_ACCESS_SETTINGS -d "package:$PACKAGE_ID" >/dev/null 2>&1 || true
        warn "Manual action required: find 'Cognitive Clone' and enable usage access on the device (deep link is best-effort)."
    fi

    WHITELIST="$(adb_shell dumpsys deviceidle whitelist || true)"
    if printf '%s' "$WHITELIST" | grep -q "$PACKAGE_ID"; then
        ok "Battery optimization exemption is granted."
    else
        info "Battery optimization exemption is NOT granted. Opening the system dialog..."
        adb_shell am start -a android.settings.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS -d "package:$PACKAGE_ID" >/dev/null 2>&1 || true
        warn "Manual action required: tap 'Allow' on the dialog that just opened on the device."
    fi
else
    section "Skipping permission grant/check (--skip-permissions)"
fi

section "Starting the app"

adb_shell monkey -p "$PACKAGE_ID" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1 || true
sleep 2

APP_PID="$(adb_shell pidof "$PACKAGE_ID" 2>/dev/null | tr -d '\r\n' || true)"
if [ -n "$APP_PID" ]; then
    ok "App process is running (pid $APP_PID)."
else
    warn "Could not confirm the app process is running."
fi

info "Starting the sensing session via the dev deep link..."
adb_shell am start -a android.intent.action.VIEW -d "cognitiveclone://dev/start-sensing" "$PACKAGE_ID" >/dev/null 2>&1 || true

section "Checking registration with the laptop backend"

REGISTERED=0
BACKEND_BASE="http://127.0.0.1:$PORT"
if command -v curl >/dev/null 2>&1; then
    for i in 1 2 3 4 5; do
        RESP="$(curl -s -m 3 "$BACKEND_BASE/api/v1/devices/phone/state" || true)"
        if printf '%s' "$RESP" | grep -q '"connected"[[:space:]]*:[[:space:]]*true'; then
            REGISTERED=1
            break
        fi
        sleep 2
    done
else
    warn "curl not found -- skipping registration check."
fi

if [ "$REGISTERED" -eq 1 ]; then
    ok "Phone is registered and connected to the laptop backend."
else
    info "Phone is not (yet) showing as connected. This can mean: the backend isn't running, the app hasn't finished pairing/onboarding, or the deep link fired before Compose finished composing -- check the app's Connection screen on the device."
fi

echo ""
echo "Done. Any 'Manual action required' lines above need a tap on the device before that capability will report operational."
