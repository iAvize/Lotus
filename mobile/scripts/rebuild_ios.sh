#!/bin/bash
# Rebuild + install Lotus Beta on a connected iPhone — no Expo account needed.
# Usage: bash mobile/scripts/rebuild_ios.sh
set -euo pipefail

cd "$(dirname "$0")/.."

UDID=$(xcrun devicectl list devices 2>/dev/null \
  | grep -i iphone | grep -oE '[0-9A-F]{8}-[0-9A-F]{16}' | head -1)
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
xcodebuild -workspace ios/LotusBeta.xcworkspace \
  -scheme LotusBeta -configuration Release \
  -destination "platform=iOS,id=$UDID" \
  -derivedDataPath "$BUILD_DIR" \
  -allowProvisioningUpdates build

# devicectl install can fail transiently (CoreDeviceError 3002) — retry a few
# times before giving up.
INSTALLED=0
for i in 1 2 3; do
  if xcrun devicectl device install app --device "$UDID" \
      "$BUILD_DIR/Build/Products/Release-iphoneos/LotusBeta.app"; then
    INSTALLED=1; break
  fi
  echo "install attempt $i failed — retrying in 15s"
  sleep 15
done
[ "$INSTALLED" -eq 1 ] || { echo "Install failed after 3 attempts." >&2; exit 1; }
echo "Done — Lotus Beta updated on the iPhone."
