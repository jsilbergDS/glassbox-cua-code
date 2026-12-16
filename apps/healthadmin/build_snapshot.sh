#!/usr/bin/env bash
# Build the HealthAdminBench snapshot: $GB_DATA/snapshots/healthadmin/{src,db,state,deps,image}.
#   src   : benchmark/v3/portals at the pinned commit, without node_modules/.next (what the agent sees)
#   deps  : path of the shared built tree whose node_modules episodes mount read-only
#   db    : empty placeholder (no database; app state lives in the browser's localStorage)
#   state : downloads/ for the browser
set -euo pipefail
COMMIT=b88844c8c3e42af717742d795b2c100e646b9b2b   # som-shahlab/health-admin-bench, pinned commit on main
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
REPO="$GB_DATA/repos/health-admin-bench"
DEPS="$GB_DATA/hab/portals"
SNAP="$GB_DATA/snapshots/healthadmin"
[ -d "$REPO/.git" ] || git clone -q https://github.com/som-shahlab/health-admin-bench.git "$REPO"
git -C "$REPO" fetch -q origin && git -C "$REPO" checkout -q "$COMMIT"
docker build -q -t glassbox/healthadmin:dev "$HERE/image" >/dev/null
# Shared deps: npm ci once at this commit (package-lock.json pins every version).
if ! cmp -s "$REPO/benchmark/v3/portals/package-lock.json" "$DEPS/package-lock.json" 2>/dev/null \
   || [ ! -d "$DEPS/node_modules" ]; then
  rm -rf "$DEPS" && mkdir -p "$(dirname "$DEPS")" && cp -a "$REPO/benchmark/v3/portals" "$DEPS"
  docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$DEPS:/app" -w /app glassbox/healthadmin:dev \
    npm ci --no-audit --no-fund >/dev/null
fi
sudo rm -rf "$SNAP" && sudo mkdir -p "$SNAP/db" "$SNAP/state/downloads" && sudo chown -R "$(id -u):$(id -g)" "$SNAP"
mkdir -p "$SNAP/src"
tar -C "$REPO/benchmark/v3/portals" --exclude=./node_modules --exclude=./.next -cf - . | tar -C "$SNAP/src" -xf -
chmod 777 "$SNAP/state/downloads"   # the browser runs as uid 1001
echo "$DEPS" > "$SNAP/deps"
cat > "$SNAP/manifest.json" <<JSON
{"app": "healthadmin", "repo": "https://github.com/som-shahlab/health-admin-bench",
 "commit": "$(git -C "$REPO" rev-parse HEAD)", "path": "benchmark/v3/portals",
 "image": "glassbox/healthadmin:dev"}
JSON
echo "snapshot ready at $SNAP"
