#!/usr/bin/env bash
set -euo pipefail
# Build the Snipe-IT snapshot: source at SWEeper's reference (fixed) commit (so SWEeper-Bench's
# own bug for this app is absent) plus a seeded DB datadir. Writes $GB_DATA/snapshots/snipe-it/{src,db,manifest.json}
# (plus warm caches) and, in git, apps/snipe-it/snapshot/{base dump,manifest.json}.
# Optional hooks from hooks.sh: snapshot_after_seed, snapshot_settle, snapshot_after_stop,
# snapshot_dump (file datastores: write a reviewable copy into snapshot/, print its path).
# Versioned bases (apps/lib/build_version.sh): GB_COMMIT, GB_IMAGE, GB_SNAP_NAME, GB_PATCH.
# Unset, this builds the default base.
APP=snipe-it
REPO=https://github.com/grokability/snipe-it
COMMIT="${GB_COMMIT:-6703448b80c2fd6acdc83fe398b81d4372b9784c}"   # default: sweeper-168 reference_commit
IMAGE="${GB_IMAGE:-ghcr.io/evigbyen/sweeper-168:alpha}"
export APP_IMAGE="$IMAGE"
SNAP_NAME="${GB_SNAP_NAME:-$APP}"
TAG_SUFFIX=""; [ "$SNAP_NAME" = "$APP" ] || TAG_SUFFIX="-$(echo "$SNAP_NAME" | tr -c 'a-z0-9\n' '-')"
DB_IMAGE=mariadb:10.11.18
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
SNAP="$GB_DATA/snapshots/$SNAP_NAME"
CLONE="$GB_DATA/repos/$APP"
export COMPOSE_PROJECT_NAME="${GB_PROJECT_PREFIX:-gb-pipe}-$APP-snapshot-build$TAG_SUFFIX"
export EPISODE_DIR="$GB_DATA/episodes/$APP/snapshot-build$TAG_SUFFIX"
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
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker pull -q "$IMAGE" >/dev/null
cp -a "$SNAP/src/." "$EPISODE_DIR/src/"

# 2. Fresh DB, schema + base seed through the app (start.sh seed)
compose up -d --wait db
compose run --rm --no-deps app seed
hook snapshot_after_seed

# 3. Settle: start once like an episode, so lazy first-request writes happen now.
compose up -d --no-deps app
wait_healthy
hook snapshot_settle
compose stop --timeout 5 app
hook snapshot_after_stop

# The app must not write into the agent-visible source tree (bytecode, builds, caches):
# those files would show up in every episode's final.diff.
if ! sudo diff -rq "$SNAP/src" "$EPISODE_DIR/src" >/dev/null; then
  echo "the app wrote into src (fix start.sh to build/cache outside the source):" >&2
  sudo diff -rq "$SNAP/src" "$EPISODE_DIR/src" | head -20 >&2
  exit 1
fi

# 4. Dump for git (review/diffing; resets use the physical copy), then copies
# Versioned bases (GB_SNAP_NAME set) keep their dump and manifest in the snapshot dir only;
# apps/lib/build_version.sh records them in snapshot/versions/.
if [ -z "$TAG_SUFFIX" ]; then OUTDIR="$HERE/snapshot"; else OUTDIR="$(mktemp -d)"; fi
mkdir -p "$OUTDIR"
compose exec -T db $DB_DUMP | gzip -n > "$OUTDIR/base.sql.gz"
DUMP="$OUTDIR/base.sql.gz"
compose stop --timeout 30 db
sudo cp -a "$EPISODE_DIR/db" "$SNAP/db"
compose down --volumes >/dev/null
sudo rm -rf "$EPISODE_DIR"

digest() { docker image inspect --format '{{index .RepoDigests 0}}' "$1"; }
src_hash="$(cd "$SNAP/src" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)"
cat > "$OUTDIR/manifest.json" <<JSON
{
  "app": "$APP",
  "case_id": "sweeper-168",
  "repo": "$REPO",
  "commit": "$COMMIT",
  "image": "$IMAGE",
  "image_digest": "$(digest "$IMAGE")",
  "db_kind": "mariadb",
  "db_image": "${DB_IMAGE:+$(digest "$DB_IMAGE")}",
  "src_sha256": "$src_hash",
  "dump": "${DUMP:+$(basename "$DUMP")}",
  "dump_sha256": "${DUMP:+$(sha256sum "$DUMP" | cut -c1-64)}"
}
JSON
cp "$OUTDIR/manifest.json" "$SNAP/manifest.json"
if [ -n "$TAG_SUFFIX" ]; then sudo cp "$DUMP" "$SNAP/base.sql.gz"; rm -rf "$OUTDIR"; fi
echo "snapshot ready at $SNAP"
