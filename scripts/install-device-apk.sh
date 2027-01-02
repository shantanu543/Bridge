#!/usr/bin/env bash
# Install the exported development APK on one explicitly selected physical device.
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
sdk_root="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/Library/Android/sdk}}"
adb_bin="$sdk_root/platform-tools/adb"
apk_path="$repo_root/dist/android/Bridge-0.1.0-dev-usb.apk"
if [[ ! -x "$adb_bin" ]]; then
    echo "Android platform-tools not found. Set ANDROID_SDK_ROOT to your SDK directory." >&2
    exit 1
fi
if [[ ! -f "$apk_path" ]]; then
    echo "Export the USB development APK first; see docs/android-device-testing.md." >&2
    exit 1
fi
device_serial="${1:-}"
if [[ -z "$device_serial" ]]; then
    devices=()
    while read -r serial state; do
        if [[ "$state" == "device" && "$serial" != emulator-* ]]; then devices+=("$serial"); fi
    done < <("$adb_bin" devices)
    if [[ ${#devices[@]} -ne 1 ]]; then
        echo "Connect and authorize one Android phone, or pass its serial as the first argument." >&2
        "$adb_bin" devices -l
        exit 1
    fi
    device_serial="${devices[0]}"
fi
if [[ "$device_serial" == emulator-* ]]; then
    echo "This script targets a physical Android device. Use the emulator build for emulators." >&2
    exit 1
fi
if [[ "$("$adb_bin" -s "$device_serial" get-state)" != "device" ]]; then
    echo "The selected device is not authorized. Accept USB debugging on the phone." >&2
    exit 1
fi
if ! curl --fail --silent http://127.0.0.1:8001/health/ready >/dev/null; then
    echo "Start the local Bridge API and database first; see docs/android-device-testing.md." >&2
    exit 1
fi
"$adb_bin" -s "$device_serial" reverse tcp:8001 tcp:8001
"$adb_bin" -s "$device_serial" install -r "$apk_path"
"$adb_bin" -s "$device_serial" shell am start -S -n com.bridge.app.dev/com.bridge.app.BridgeActivity
echo "Bridge Dev is installed. Keep the phone connected and the Mac API running."
