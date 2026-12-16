#!/usr/bin/env bash
# Build the Firefly III snapshot: source at SWEeper's reference (fixed) commit plus a
# seeded DB datadir (so SWEeper-Bench's own bug for this app is absent).
# Writes $GB_DATA/snapshots/firefly-iii/{src,db,manifest.json} and, in git,
# apps/firefly-iii/snapshot/{base.sql.gz,manifest.json}.
#
# Versioned bases (apps/lib/build_version.sh) set, all optional:
#   GB_COMMIT     commit to archive (default: the SWEeper reference commit below)
#   GB_IMAGE      app image (default: SWEeper's image). Official release images
#                 (fireflyiii/core:version-<x.y.z>) work too; start.sh finds their vendor/.
#   GB_SNAP_NAME  snapshot dir under $GB_DATA/snapshots (default: firefly-iii)
#   GB_PATCH      a diff applied to the archived source before seeding
# Only the default build writes apps/firefly-iii/snapshot/{base.sql.gz,manifest.json};
# a versioned build keeps its dump and manifest in its snapshot dir.
set -euo pipefail

REPO=https://github.com/firefly-iii/firefly-iii.git
DEFAULT_COMMIT=048db14a08f877f8eecfc79f788a5cbcdfe8fe35   # sweeper-051 reference_commit
DEFAULT_IMAGE=ghcr.io/evigbyen/sweeper-051:alpha
COMMIT="${GB_COMMIT:-$DEFAULT_COMMIT}"
IMAGE="${GB_IMAGE:-$DEFAULT_IMAGE}"
export APP_IMAGE="$IMAGE"
SNAP_NAME="${GB_SNAP_NAME:-firefly-iii}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
SNAP="$GB_DATA/snapshots/$SNAP_NAME"
CLONE="$GB_DATA/repos/firefly-iii"
if [ "$SNAP_NAME" = firefly-iii ]; then
  export COMPOSE_PROJECT_NAME=gb-firefly-iii-snapshot-build
  export EPISODE_DIR="$GB_DATA/episodes/firefly-iii/snapshot-build"
  DUMP="$HERE/snapshot/base.sql.gz"
else
  tag="$(echo "$SNAP_NAME" | tr -c 'a-z0-9\n' '-')"
  export COMPOSE_PROJECT_NAME="gb-firefly-iii-snapshot-build-$tag"
  export EPISODE_DIR="$GB_DATA/episodes/firefly-iii/snapshot-build-$tag"
  DUMP="$(mktemp /tmp/gb-firefly-iii-base-XXXX.sql.gz)"
fi
compose() { docker compose -f "$HERE/compose.yml" "$@"; }

# 1. Source tree at the pinned commit
[ -d "$CLONE/.git" ] || git clone -q "$REPO" "$CLONE"
git -C "$CLONE" cat-file -e "$COMMIT^{commit}" 2>/dev/null || git -C "$CLONE" fetch -q origin "$COMMIT"
COMMIT="$(git -C "$CLONE" rev-parse "$COMMIT^{commit}")"
sudo rm -rf "$SNAP" "$EPISODE_DIR"
mkdir -p "$SNAP/src" "$EPISODE_DIR/src" "$EPISODE_DIR/db"
git -C "$CLONE" archive "$COMMIT" | tar -C "$SNAP/src" -xf -
if [ -n "${GB_PATCH:-}" ]; then patch -p1 --forward --no-backup-if-mismatch -d "$SNAP/src" < "$GB_PATCH"; fi
cp -a "$SNAP/src/." "$EPISODE_DIR/src/"

# 2. Fresh DB, then migrations + Firefly seeders + owner account (start.sh seed)
compose down --volumes >/dev/null 2>&1 || true
compose up -d --wait db
compose run --rm --no-deps app seed

# 2b. Settle: let the first page request write any lazy defaults before the snapshot.
# Do that now, so episodes start from a DB that app startup doesn't change.
source "$HERE/app.conf"
source "$HERE/../lib/health.sh"
compose up -d --no-deps app
wait_healthy
compose stop --timeout 5 app

# 3. Logical dump for git, then a clean shutdown and a physical copy for fast resets
mkdir -p "$HERE/snapshot"
compose exec -T db mariadb-dump -uroot -pgb-root --skip-dump-date --single-transaction \
  firefly | gzip -n > "$DUMP"
compose stop --timeout 30 db
sudo cp -a "$EPISODE_DIR/db" "$SNAP/db"
compose down --volumes >/dev/null
sudo rm -rf "$EPISODE_DIR"

src_hash="$(cd "$SNAP/src" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)"
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker pull -q "$IMAGE" >/dev/null
MANIFEST="$(mktemp)"; chmod 644 "$MANIFEST"
cat > "$MANIFEST" <<EOF
{
  "app": "firefly-iii",
  "case_id": "sweeper-051",
  "repo": "$REPO",
  "commit": "$COMMIT",
  "image": "$IMAGE",
  "image_digest": "$(docker image inspect --format '{{index .RepoDigests 0}}' "$IMAGE")",
  "db_image": "$(docker image inspect --format '{{index .RepoDigests 0}}' mariadb:10.11.18)",
  "src_sha256": "$src_hash",
  "dump_sha256": "$(sha256sum "$DUMP" | cut -c1-64)"${GB_PATCH:+,
  "patch": "applied"}
}
EOF
if [ "$SNAP_NAME" = firefly-iii ]; then
  cp "$MANIFEST" "$HERE/snapshot/manifest.json"
else
  sudo cp "$DUMP" "$SNAP/base.sql.gz"; rm -f "$DUMP"
fi
sudo cp "$MANIFEST" "$SNAP/manifest.json"; rm -f "$MANIFEST"
echo "snapshot ready at $SNAP"
