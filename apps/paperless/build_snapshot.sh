#!/usr/bin/env bash
# Build the Paperless-ngx base snapshot: the repo at the pinned release (the agent's
# editable tree), a migrated Postgres datadir with the test user, and empty app state.
# Writes $GB_DATA/snapshots/paperless/{src,db,state,manifest.json} and
# apps/paperless/snapshot/manifest.json. Not a SWEeper-Bench app.
set -euo pipefail

REPO=https://github.com/paperless-ngx/paperless-ngx.git
TAG=v3.3.3
# Versioned bases (apps/lib/build_version.sh): GB_COMMIT, GB_IMAGE, GB_SNAP_NAME, GB_PATCH.
DEFAULT_IMAGE=ghcr.io/paperless-ngx/paperless-ngx:3.3.3
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
SNAP_NAME="${GB_SNAP_NAME:-paperless}"
SNAP="$GB_DATA/snapshots/$SNAP_NAME"
IMAGE="${GB_IMAGE:-$DEFAULT_IMAGE}"
export APP_IMAGE="$IMAGE"
CLONE="$GB_DATA/repos/paperless-ngx"
export COMPOSE_PROJECT_NAME="gb-paperless-snapshot-build-$(echo "$SNAP_NAME" | tr -c 'a-z0-9\n' '-')"
export EPISODE_DIR="$GB_DATA/episodes/paperless/snapshot-build-$(echo "$SNAP_NAME" | tr -c 'a-z0-9\n' '-')"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }

[ -d "$CLONE/.git" ] || sudo git clone -q "$REPO" "$CLONE"
sudo git -C "$CLONE" fetch -q --tags
COMMIT="$(sudo git -C "$CLONE" rev-parse "${GB_COMMIT:-$TAG}^{commit}")"

compose down --volumes >/dev/null 2>&1 || true
sudo rm -rf "$SNAP" "$EPISODE_DIR"
mkdir -p "$SNAP/src" "$EPISODE_DIR"/{src,db} "$EPISODE_DIR"/state/{data,media,consume}
sudo git -C "$CLONE" archive "$COMMIT" | tar -C "$SNAP/src" -xf -
if [ -n "${GB_PATCH:-}" ]; then sudo patch -p1 --forward -d "$SNAP/src" < "$GB_PATCH"; fi
cp -a "$SNAP/src/." "$EPISODE_DIR/src/"
sudo chown -R 1000:1000 "$EPISODE_DIR/state"

# Migrate and create the test user, then one full start so first-run work settles.
compose up -d --wait db broker
compose run --rm --no-deps app seed
source "$HERE/app.conf"
source "$HERE/../lib/health.sh"
start=$SECONDS
compose up -d --no-deps app
wait_healthy
echo "cold start to healthy: $((SECONDS - start)) s"
compose stop --timeout 20 app
compose stop --timeout 30 db

sudo cp -a "$EPISODE_DIR/db" "$SNAP/db"
sudo cp -a "$EPISODE_DIR/state" "$SNAP/state"
compose down --volumes >/dev/null
sudo rm -rf "$EPISODE_DIR"

docker image inspect "$IMAGE" >/dev/null 2>&1 || docker pull -q "$IMAGE" >/dev/null
MANIFEST="$(mktemp)"
cat > "$MANIFEST" <<JSON
{
  "app": "paperless",
  "repo": "$REPO",
  "tag": "${GB_COMMIT:-$TAG}",
  "commit": "$COMMIT",
  "image": "$IMAGE",
  "image_digest": "$(docker image inspect --format '{{index .RepoDigests 0}}' "$IMAGE")",
  "patch": "${GB_PATCH:+applied}"
}
JSON
# mktemp files are 0600; the task-snapshot builder reads this without sudo.
chmod 644 "$MANIFEST"
sudo cp "$MANIFEST" "$SNAP/manifest.json"
# The repo's manifest describes the default base only; versioned bases are recorded by
# apps/lib/build_version.sh in snapshot/versions/.
if [ "$SNAP_NAME" = paperless ]; then mkdir -p "$HERE/snapshot"; cp "$MANIFEST" "$HERE/snapshot/manifest.json"; fi
rm -f "$MANIFEST"
echo "snapshot ready at $SNAP"
