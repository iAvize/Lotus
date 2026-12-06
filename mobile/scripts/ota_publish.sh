#!/bin/bash
# Publish a JS-only OTA update for Lotus Beta (Firebase Hosting).
# The installed app fetches https://lotus-updates.web.app/manifest.json on launch.
# expo-updates requires the expo-protocol-version response header, which
# GitHub Pages cannot serve — Firebase Hosting adds it via firebase.json.
# Usage: bash mobile/scripts/ota_publish.sh
set -euo pipefail

# Prefer a newer local node when present — Expo CLI requires >=22.13 and the
# system node on the Mac is older. No-op on machines without ~/.local/node22.
[ -d "$HOME/.local/node22/bin" ] && export PATH="$HOME/.local/node22/bin:$PATH"

cd "$(dirname "$0")/.."
OUT=dist-ota
SITE=/tmp/lotus-fb
BASE_URL="https://lotus-updates.web.app"
PLATFORM="${1:-android}"   # android or ios
MANIFEST="manifest.json"; [ "$PLATFORM" = "ios" ] && MANIFEST="ios-manifest.json"

echo "Exporting $PLATFORM bundle..."
npx expo export --platform "$PLATFORM" --output-dir "$OUT" >/dev/null

mkdir -p "$SITE/public"
cp "$(dirname "$0")/firebase.json" "$SITE/firebase.json"
# Clear this platform's stale bundles first: exports land alongside old ones
# otherwise, and the manifest generator could point at a previous .hbc file.
# Only this platform's dir — the other platform's live bundle must stay.
rm -rf "$SITE/public/_expo/static/js/$PLATFORM"
cp -R "$OUT/_expo" "$SITE/public/"

# Generate the expo-updates protocol manifest for this bundle.
# launchAsset.key MUST be unique per bundle: the Android client stores assets as
# <key>.hbc in .expo-internal and skips files that already exist. A constant
# "bundle" key makes every update silently reuse the stale first-ever copy.
python3 - << PYEOF
import base64, hashlib, json, os, uuid
from datetime import datetime, timezone
os.chdir("$SITE/public")
bundle = None
for root, _, files in os.walk("_expo/static/js/$PLATFORM"):
    for f in files:
        if f.endswith(".hbc"):
            bundle = os.path.join(root, f).replace(os.sep, "/")
assert bundle, "no $PLATFORM bundle exported"
digest = base64.urlsafe_b64encode(hashlib.sha256(open(bundle, "rb").read()).digest()).decode().rstrip("=")
key = "bundle-" + digest[:10].replace("-", "x").replace("_", "y")
m = {"id": str(uuid.uuid4()), "createdAt": (lambda n: n.strftime("%Y-%m-%dT%H:%M:%S.") + f"{n.microsecond // 1000:03d}Z")(datetime.now(timezone.utc)),
     "runtimeVersion": json.load(open("$(pwd)/$OUT/../app.json"))["expo"]["version"],
     "launchAsset": {"key": key, "contentType": "application/javascript",
                     "url": "$BASE_URL/" + bundle, "hash": digest},
     "assets": [], "metadata": {}, "extra": {}}
json.dump(m, open("$MANIFEST", "w"))
print("wrote $MANIFEST ->", bundle, "key", key)
PYEOF

# The deploy replaces the WHOLE site, so both platforms' bundles must be in
# $SITE first. OTA_DEPLOY=0 stages one platform without deploying:
#   OTA_DEPLOY=0 bash mobile/scripts/ota_publish.sh ios && bash mobile/scripts/ota_publish.sh android
if [ "${OTA_DEPLOY:-1}" = "0" ]; then echo "Staged $PLATFORM in $SITE (not deployed)"; exit 0; fi
for m in manifest.json ios-manifest.json; do
  [ -f "$SITE/public/$m" ] || { echo "Refusing to deploy: $SITE/public/$m missing (would wipe that platform's OTA). Stage it first." >&2; exit 1; }
done
cd "$SITE" && npx firebase-tools deploy --only hosting:lotus-updates --project lotus-updates
echo "Published to $BASE_URL/$MANIFEST"
