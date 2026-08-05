#!/usr/bin/env bash
#
# bash counterpart to cleanup_android.ps1 -- keep the two in sync.
#
# Reverses what setup_android.sh did on a connected device: stops the app,
# removes the adb reverse tunnel, and optionally revokes granted
# permissions and/or uninstalls the app.
#
# Usage:
#   ./cleanup_android.sh [--serial SERIAL] [--port 8420] [--uninstall]

set -euo pipefail

SERIAL=""
PORT=8420
UNINSTALL=0
PACKAGE_ID="com.cognitiveclone.phone"

while [ $# -gt 0 ]; do
    case "$1" in
        --serial) SERIAL="$2"; shift 2 ;;
        --port) PORT="$2"; shift 2 ;;
        --uninstall) UNINSTALL=1; shift ;;
        *) echo "Unknown argument: $1" >&2; exit 1 ;;
    esac
done

ok()   { echo "  [OK] $*"; }
warn() { echo "  [WARN] $*"; }
info() { echo "  $*"; }

adb_() {
    if [ -n "$SERIAL" ]; then
        adb -s "$SERIAL" "$@"
    else
        adb "$@"
    fi
}

echo "== Detecting devices =="
DEVICES_RAW="$(adb devices -l | tail -n +2 | sed '/^\s*$/d')"
DEVICE_COUNT=0
if [ -n "$DEVICES_RAW" ]; then
    DEVICE_COUNT="$(printf '%s\n' "$DEVICES_RAW" | wc -l | tr -d ' ')"
fi

if [ "$DEVICE_COUNT" -eq 0 ]; then
    info "No device connected -- nothing to clean up. Exiting."
    exit 0
fi
if [ "$DEVICE_COUNT" -gt 1 ] && [ -z "$SERIAL" ]; then
    warn "Multiple devices attached. Re-run with --serial <id>:"
    printf '%s\n' "$DEVICES_RAW" | while read -r line; do info "  $line"; done
    exit 0
fi
if [ -z "$SERIAL" ]; then
    SERIAL="$(printf '%s\n' "$DEVICES_RAW" | head -n1 | awk '{print $1}')"
fi
ok "Using device $SERIAL"

echo "== Stopping the app =="
adb_ shell am force-stop "$PACKAGE_ID" >/dev/null 2>&1 || true
ok "app force-stopped (if it was running)"

echo "== Removing adb reverse tcp:$PORT =="
adb_ reverse --remove "tcp:$PORT" >/dev/null 2>&1 || true
ok "reverse tunnel removed (if it existed)"

echo "== Revoking granted runtime permissions =="
for perm in \
    android.permission.ACTIVITY_RECOGNITION \
    android.permission.POST_NOTIFICATIONS \
    android.permission.ACCESS_FINE_LOCATION \
    android.permission.ACCESS_COARSE_LOCATION
do
    adb_ shell pm revoke "$PACKAGE_ID" "$perm" >/dev/null 2>&1 || true
done
ok "revoke attempted for the four normal runtime permissions"
info "Note: notification listener access, usage access, and battery optimization exemption were granted by hand in Settings and are not revoked by this script -- turn them off manually if desired."

if [ "$UNINSTALL" -eq 1 ]; then
    echo "== Uninstalling =="
    adb_ uninstall "$PACKAGE_ID"
    ok "uninstalled $PACKAGE_ID"
else
    info "App left installed (pass --uninstall to remove it)."
fi

echo ""
echo "Cleanup complete."
