#!/usr/bin/env bash
set -euo pipefail
# Build the Karakeep snapshot: source at SWEeper's reference (fixed) commit (so SWEeper-Bench's
# own bug for this app is absent) plus a seeded DB datadir. Writes $GB_DATA/snapshots/karakeep/{src,db,manifest.json}
# (plus warm caches) and, in git, apps/karakeep/snapshot/{base dump,manifest.json}.
# Optional hooks from hooks.sh: snapshot_after_seed, snapshot_settle, snapshot_after_stop,
# snapshot_dump (file datastores: write a reviewable copy into snapshot/, print its path).
APP=karakeep
REPO=https://github.com/karakeep-app/karakeep
DEFAULT_COMMIT=12d3371d12d5709adc6e23b53792cf1dc28a8a06   # sweeper-092 reference_commit
DEFAULT_IMAGE=ghcr.io/evigbyen/sweeper-092:alpha
# Versioned bases (apps/lib/build_version.sh): GB_COMMIT, GB_IMAGE, GB_SNAP_NAME, GB_PATCH.
# Unset, this builds the default base.
COMMIT="${GB_COMMIT:-$DEFAULT_COMMIT}"
IMAGE="${GB_IMAGE:-$DEFAULT_IMAGE}"
export APP_IMAGE="$IMAGE"   # compose.yml: image: ${APP_IMAGE:-<default>}
DB_IMAGE=
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
SNAP_NAME="${GB_SNAP_NAME:-$APP}"
SNAP="$GB_DATA/snapshots/$SNAP_NAME"
CLONE="$GB_DATA/repos/$APP"
if [ "$SNAP_NAME" = "$APP" ]; then BUILD_ID=snapshot-build
else BUILD_ID="snapshot-build-$(echo "${SNAP_NAME#"$APP"@}" | tr -c 'a-z0-9\n' '-')"; fi
export COMPOSE_PROJECT_NAME="${GB_PROJECT_PREFIX:-gb-pipe}-$APP-$BUILD_ID"
export EPISODE_DIR="$GB_DATA/episodes/$APP/$BUILD_ID"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }
source "$HERE/app.conf"
source "$HERE/../lib/health.sh"
[ -f "$HERE/hooks.sh" ] && source "$HERE/hooks.sh"
hook() { if declare -F "$1" >/dev/null; then "$@"; fi; }

# 1. Source tree at the pinned commit
[ -d "$CLONE/.git" ] || git clone -q "$REPO" "$CLONE"
git -C "$CLONE" cat-file -e "$COMMIT^{commit}" 2>/dev/null || git -C "$CLONE" fetch -q origin "$COMMIT"
compose down --volumes >/dev/null 2>&1 || true
sudo rm -rf "$SNAP" "$EPISODE_DIR"
mkdir -p "$SNAP/src" "$EPISODE_DIR/src" "$EPISODE_DIR/db"
git -C "$CLONE" archive "$COMMIT" | tar -C "$SNAP/src" -xf -
if [ -n "${GB_PATCH:-}" ]; then patch -p1 --forward -d "$SNAP/src" < "$GB_PATCH"; fi
cp -a "$SNAP/src/." "$EPISODE_DIR/src/"

# 2. Fresh DB, schema + base seed through the app (start.sh seed)
compose run --rm --no-deps app seed
hook snapshot_after_seed

# 3. Settle: start once like an episode, so lazy first-request writes happen now.
compose up -d --no-deps app
wait_healthy
hook snapshot_settle
compose stop --timeout 10 app
hook snapshot_after_stop

# The app must not write into the agent-visible source tree (bytecode, builds, caches):
# those files would show up in every episode's final.diff.
if ! sudo diff -rq "$SNAP/src" "$EPISODE_DIR/src" >/dev/null; then
  echo "the app wrote into src (fix start.sh to build/cache outside the source):" >&2
  sudo diff -rq "$SNAP/src" "$EPISODE_DIR/src" | head -20 >&2
  exit 1
fi

# 4. Dump for git (review/diffing; resets use the physical copy), then copies.
# Versioned bases keep their dump next to their record in snapshot/versions/.
mkdir -p "$HERE/snapshot/versions"
if [ "$SNAP_NAME" = "$APP" ]; then DUMP="$HERE/snapshot/base.sql.gz"
else DUMP="$HERE/snapshot/versions/${COMMIT:0:12}.sql.gz"; fi
sudo python3 - "$EPISODE_DIR/db/$DB_FILE" <<'PY' | gzip -n > "$DUMP"
import sqlite3, sys
con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
for line in con.iterdump():
    print(line)
PY
sudo cp -a "$EPISODE_DIR/db" "$SNAP/db"
compose down --volumes >/dev/null
sudo rm -rf "$EPISODE_DIR"

# Locally built images (glassbox/karakeep:<commit12>) have no repo digest: use the image id.
digest() { docker image inspect --format '{{if .RepoDigests}}{{index .RepoDigests 0}}{{else}}{{.Id}}{{end}}' "$1"; }
src_hash="$(cd "$SNAP/src" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)"
MANIFEST="$(mktemp)"
cat > "$MANIFEST" <<JSON
{
  "app": "$APP",
  "case_id": "sweeper-092",
  "repo": "$REPO",
  "commit": "$COMMIT",
  "image": "$IMAGE",
  "image_digest": "$(digest "$IMAGE")",
  "db_kind": "file",
  "db_image": "${DB_IMAGE:+$(digest "$DB_IMAGE")}",
  "src_sha256": "$src_hash",
  "dump": "${DUMP:+$(basename "$DUMP")}",
  "dump_sha256": "${DUMP:+$(sha256sum "$DUMP" | cut -c1-64)}",
  "patch": "${GB_PATCH:+applied}"
}
JSON
sudo install -m 644 "$MANIFEST" "$SNAP/manifest.json"
# The repo's manifest describes the default base only (versions: build_version.sh records).
if [ "$SNAP_NAME" = "$APP" ]; then cp "$MANIFEST" "$HERE/snapshot/manifest.json"; fi
rm -f "$MANIFEST"
echo "snapshot ready at $SNAP"
