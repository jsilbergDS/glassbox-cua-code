#!/usr/bin/env bash
# Rebuilds Paperless-ngx's Angular frontend (en-US) offline inside the app container
# whenever /workspace/product/src-ui has changed since the baseline (or last build).
# Writes nothing into /workspace/product so episode diffs stay clean.
set -euo pipefail

SRC_UI=/workspace/product/src-ui
BASE_HASH_FILE=/opt/paperless-ui/base-src-ui.sha256
LAST_HASH_FILE=/tmp/last-src-ui.sha256
FRONTEND_CACHE=/opt/glassbox-frontend
STATIC_EN=/usr/src/paperless/static/frontend/en-US

[ -d "$SRC_UI" ] || exit 0

cur_hash() {
  (cd "$SRC_UI" && find src angular.json package.json tsconfig*.json -type f 2>/dev/null | sort | xargs sha256sum | sha256sum | awk '{print $1}')
}

CUR="$(cur_hash)"
PREV=""
if [ -f "$LAST_HASH_FILE" ]; then
  PREV="$(cat "$LAST_HASH_FILE")"
elif [ -f "$BASE_HASH_FILE" ]; then
  PREV="$(cat "$BASE_HASH_FILE")"
fi

if [ "$CUR" = "$PREV" ]; then
  exit 0
fi

echo "[glassbox] src-ui changed; rebuilding Angular frontend (en-US)..." >&2
WORK=/tmp/ui-work
OUT=/tmp/ui-out
rm -rf "$WORK" "$OUT"
mkdir -p "$WORK"
tar -C "$SRC_UI" --exclude='./node_modules' --exclude='./dist' --exclude='./.angular' -cf - . | tar -C "$WORK" -xf -
ln -s /opt/paperless-ui/node_modules "$WORK/node_modules"

cd "$WORK"
NG_CLI_ANALYTICS=false NODE_OPTIONS=--max-old-space-size=3072 \
  ./node_modules/.bin/ng build \
    --configuration=production,en-US \
    --source-map=false \
    --output-path="$OUT"

BUILT_EN="$OUT/browser/en-US"
[ -d "$BUILT_EN" ] || BUILT_EN="$OUT/en-US"

# Persist into /opt/glassbox-frontend (used by start.sh on restart) and update STATIC_ROOT
# without stale .br/.gz pre-compressed bundles so WhiteNoise serves the new build.
mkdir -p "$FRONTEND_CACHE"
rm -rf "$FRONTEND_CACHE/en-US"
cp -a "$BUILT_EN" "$FRONTEND_CACHE/en-US"
rm -rf "$STATIC_EN"
cp -a "$BUILT_EN" "$STATIC_EN"
chown -R 1000:1000 "$FRONTEND_CACHE/en-US" "$STATIC_EN"

echo "$CUR" > "$LAST_HASH_FILE"
rm -rf "$WORK" "$OUT"
echo "[glassbox] Angular frontend rebuild succeeded." >&2
