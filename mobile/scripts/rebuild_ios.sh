#!/bin/bash
# Rebuild + install Lotus Beta on a connected iPhone — no Expo account needed.
# Usage: bash mobile/scripts/rebuild_ios.sh
set -euo pipefail

cd "$(dirname "$0")/.."

RETRY_WAIT="${RETRY_WAIT:-30}"   # seconds between retries (tests set 0)

# The iPhone can drop off the list for a moment — look for ~5 min.
UDID=""
for i in $(seq 1 10); do
  UDID=$(xcrun devicectl list devices 2>/dev/null \
    | grep -i iphone | grep -oE '[0-9A-F]{8}-[0-9A-F]{16}' | head -1) || true
  [ -n "$UDID" ] && break
  [ "$i" -lt 10 ] || break
  echo "iPhone not found (attempt $i of 10) — retrying in ${RETRY_WAIT}s"
  sleep "$RETRY_WAIT"
done
if [ -z "$UDID" ]; then
  echo "No iPhone connected — plug it in and trust this Mac." >&2
  exit 1
fi
echo "Installing to device $UDID"

# Xcode's pairing/DDI handshake can lag behind the USB connection (worse when
# the phone is locked). Probe the device until it's actually ready, ~5 min cap.
echo "Waiting for iPhone to finish pairing (unlock it if it stalls)..."
READY=0
for _ in $(seq 1 30); do
  xcrun devicectl device info details --device "$UDID" >/dev/null 2>&1 && READY=1 && break
  sleep 10
done
if [ "$READY" -ne 1 ]; then
  echo "iPhone never became ready — unlock it and retry." >&2
  exit 1
fi

# iOS has its own manifest (ios-manifest.json) — manifests are per-platform and
# app.json's updates.url points at the Android one. Re-point after any prebuild.
plutil -replace EXUpdatesURL -string \
  "https://lotus-updates.web.app/ios-manifest.json" \
  ios/LotusBeta/Supporting/Expo.plist

BUILD_DIR=/tmp/lotus_ios_build
APP="$BUILD_DIR/Build/Products/Release-iphoneos/LotusBeta.app"
BUILD_LOG=$(mktemp -t lotus-ios-build)
trap 'rm -f "$BUILD_LOG"' EXIT
build_once() {
  xcodebuild -workspace ios/LotusBeta.xcworkspace \
    -scheme LotusBeta -configuration Release \
    -destination "platform=iOS,id=$UDID" \
    -derivedDataPath "$BUILD_DIR" \
    -allowProvisioningUpdates build 2>&1 | tee "$BUILD_LOG"
}
# Xcode errors that usually clear by themselves: the Apple ID session not
# loaded yet, or the iPhone briefly missing. Anything else fails right away.
TEMPORARY="No Accounts|Unable to find a destination|Timed out waiting for all destinations"
build() {
  local n
  for n in 1 2 3; do
    if build_once; then return 0; fi
    if [ "$n" -eq 3 ] || ! grep -qaE "$TEMPORARY" "$BUILD_LOG"; then return 1; fi
    echo "Build attempt $n of 3 hit a temporary Xcode error — retrying in ${RETRY_WAIT}s"
    sleep "$RETRY_WAIT"
  done
}
# Hours until the provisioning profile signed into the built app expires.
profile_hours_left() {
  security cms -D -i "$APP/embedded.mobileprovision" 2>/dev/null | python3 -c '
import plistlib, sys
from datetime import datetime, timezone
exp = plistlib.loads(sys.stdin.buffer.read())["ExpirationDate"].replace(tzinfo=timezone.utc)
print(int((exp - datetime.now(timezone.utc)).total_seconds() // 3600))'
}

build

# Xcode reuses its cached free-account profile until it expires, so a re-sign
# can come out with the old expiry. Runs are 3-4 days apart (Wed + Sun), so if
# it wouldn't outlast the next run (96h) plus a few hours' margin, move
# the cached Lotus profiles aside (kept, not deleted) and build once more so
# Xcode fetches a fresh 7-day profile.
MIN_HOURS=100
REFRESH_FAILED=0
HOURS=$(profile_hours_left || echo -1)
echo "Provisioning profile: ${HOURS}h left"
if [ "$HOURS" -lt "$MIN_HOURS" ]; then
  PROFILES="$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles"
  OLD="$HOME/Library/Caches/lotus-ios-resign/old-profiles/$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$OLD"
  for f in "$PROFILES"/*.mobileprovision; do
    [ -f "$f" ] || continue
    case "$(security cms -D -i "$f" 2>/dev/null)" in
      *com.avize.lotus.beta*) mv "$f" "$OLD/" ;;
    esac
  done
  echo "Under ${MIN_HOURS}h: moved cached Lotus profiles to $OLD, re-signing for a fresh one"
  if ! build; then
    # Usually "No Accounts": Xcode's Apple ID session expired. Put the old
    # profile back and install with it; the script still exits non-zero below.
    echo "Refresh failed — restoring the previous profile" >&2
    REFRESH_FAILED=1
    mkdir -p "$PROFILES"
    for f in "$OLD"/*.mobileprovision; do
      [ -f "$f" ] && mv "$f" "$PROFILES/"
    done
    build
  fi
  HOURS=$(profile_hours_left || echo -1)
  echo "Provisioning profile after refresh: ${HOURS}h left"
  if [ "$HOURS" -lt "$MIN_HOURS" ]; then
    echo "Still under ${MIN_HOURS}h after refresh — installing anyway; check Xcode → Settings → Accounts." >&2
  fi
fi

# devicectl install can fail transiently (CoreDeviceError 3002) — retry a few
# times before giving up.
INSTALLED=0
for i in 1 2 3; do
  if xcrun devicectl device install app --device "$UDID" "$APP"; then
    INSTALLED=1; break
  fi
  echo "install attempt $i failed — retrying in 15s"
  sleep 15
done
[ "$INSTALLED" -eq 1 ] || { echo "Install failed after 3 attempts." >&2; exit 1; }
if [ "$REFRESH_FAILED" -eq 1 ]; then
  echo "Installed with the OLD profile (${HOURS}h left). No Accounts / no fresh profile: sign in again in Xcode → Settings → Accounts, then re-run." >&2
  exit 1
fi
echo "Done — Lotus Beta updated on the iPhone."
