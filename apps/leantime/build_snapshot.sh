#!/usr/bin/env bash
# Build the Leantime snapshot: source at SWEeper's reference (fixed) commit plus a
# seeded DB datadir (so SWEeper-Bench's own bug for this app is absent).
# Writes $GB_DATA/snapshots/leantime/{src,db,manifest.json} and, in git,
# apps/leantime/snapshot/{base.sql.gz,manifest.json}.
# Versioned bases (apps/lib/build_version.sh) set, all optional:
#   GB_COMMIT     commit to archive (default: the pin below)
#   GB_IMAGE      app image (default: SWEeper's image, whose vendor/ and frontend bundle
#                 match the pin; official images are leantime/leantime:<version>)
#   GB_SNAP_NAME  snapshot dir under $GB_DATA/snapshots (default: leantime)
#   GB_PATCH      diff applied to the archived source before seeding (default: none)
# A versioned build writes only $GB_DATA/snapshots/$GB_SNAP_NAME; the dump and manifest in
# git describe the default base (build_version.sh records versions in snapshot/versions/).
set -euo pipefail

REPO=https://github.com/Leantime/leantime.git
DEFAULT_COMMIT=73286318a52ea039c00bc7b843ff0d73ea22c594   # sweeper-097 reference_commit
DEFAULT_IMAGE=ghcr.io/evigbyen/sweeper-097:alpha
COMMIT="${GB_COMMIT:-$DEFAULT_COMMIT}"
IMAGE="${GB_IMAGE:-$DEFAULT_IMAGE}"
export APP_IMAGE="$IMAGE"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
SNAP_NAME="${GB_SNAP_NAME:-leantime}"
SNAP="$GB_DATA/snapshots/$SNAP_NAME"
CLONE="$GB_DATA/repos/leantime"
if [ "$SNAP_NAME" = leantime ]; then
  BUILD_ID=snapshot-build
else
  BUILD_ID="snapshot-build-$(echo "$SNAP_NAME" | tr -c 'a-z0-9\n' '-')"
fi
export COMPOSE_PROJECT_NAME="gb-leantime-$BUILD_ID"
export EPISODE_DIR="$GB_DATA/episodes/leantime/$BUILD_ID"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }

# 1. Source tree at the pinned commit (plus GB_PATCH, if given)
[ -d "$CLONE/.git" ] || git clone -q "$REPO" "$CLONE"
git -C "$CLONE" cat-file -e "$COMMIT^{commit}" 2>/dev/null || git -C "$CLONE" fetch -q origin "$COMMIT"
COMMIT="$(git -C "$CLONE" rev-parse "$COMMIT^{commit}")"
sudo rm -rf "$SNAP" "$EPISODE_DIR"
mkdir -p "$SNAP/src" "$EPISODE_DIR/src" "$EPISODE_DIR/db"
git -C "$CLONE" archive "$COMMIT" | tar -C "$SNAP/src" -xf -
if [ -n "${GB_PATCH:-}" ]; then sudo patch -p1 --forward -d "$SNAP/src" < "$GB_PATCH"; fi
cp -a "$SNAP/src/." "$EPISODE_DIR/src/"

# 2. Fresh DB, then install Leantime and load the base seed through the app
compose down --volumes >/dev/null 2>&1 || true
compose up -d --wait db
compose run --rm --no-deps app seed

# 2b. Settle: Leantime inserts default rows (with timestamps) on its first page request.
# Do that now, so episodes start from a DB that app startup doesn't change.
source "$HERE/app.conf"
source "$HERE/../lib/health.sh"
compose up -d --no-deps app
wait_healthy
compose stop --timeout 5 app

# 3. Logical dump (in git for the default base), then a clean shutdown and a physical
#    copy for fast resets
OUT="$HERE/snapshot"
[ "$SNAP_NAME" = leantime ] || OUT="$(mktemp -d)"
mkdir -p "$OUT"
compose exec -T db mariadb-dump -uroot -pgb-root --skip-dump-date --single-transaction \
  leantime | gzip -n > "$OUT/base.sql.gz"
compose stop --timeout 30 db
sudo cp -a "$EPISODE_DIR/db" "$SNAP/db"
compose down --volumes >/dev/null
sudo rm -rf "$EPISODE_DIR"

src_hash="$(cd "$SNAP/src" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)"
PATCH_LINE=""
[ -z "${GB_PATCH:-}" ] || PATCH_LINE=',
  "patch": "applied"'
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker pull -q "$IMAGE" >/dev/null
cat > "$OUT/manifest.json" <<EOF
{
  "app": "leantime",
  "case_id": "sweeper-097",
  "repo": "$REPO",
  "commit": "$COMMIT",
  "image": "$IMAGE",
  "image_digest": "$(docker image inspect --format '{{index .RepoDigests 0}}' "$IMAGE")",
  "db_image": "$(docker image inspect --format '{{index .RepoDigests 0}}' mariadb:10.11.18)",
  "src_sha256": "$src_hash",
  "dump_sha256": "$(sha256sum "$OUT/base.sql.gz" | cut -c1-64)"$PATCH_LINE
}
EOF
sudo cp "$OUT/manifest.json" "$SNAP/manifest.json"
[ "$SNAP_NAME" = leantime ] || rm -rf "$OUT"
echo "snapshot ready at $SNAP"
