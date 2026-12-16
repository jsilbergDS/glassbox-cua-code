#!/usr/bin/env bash
# Build a versioned base snapshot of an app (one pinned app version per task).
#   build_version.sh <app> <commit> [image]
# Writes $GB_DATA/snapshots/<app>@v-<commit12>/ (src, db, ..., manifest.json, image) by running
# the app's own apps/<app>/build_snapshot.sh with this contract (env, all optional):
#   GB_COMMIT     commit to archive (default: the app's pinned commit)
#   GB_IMAGE      app image to build and run with (default: the app's image)
#   GB_SNAP_NAME  snapshot dir name under $GB_DATA/snapshots (default: <app>)
#   GB_PATCH      a diff to apply to the archived source before seeding (default: none)
# and records apps/<app>/snapshot/versions/<commit12>.json, which tests/invariants checks.
#
# SWEeper-Bench's own bug for the app must be absent (tasks stay off its bugs). For SWEeper apps the
# reference (fixed) commit must be an ancestor of <commit>; otherwise SWEeper's fix
# (base..reference) is passed as GB_PATCH and must apply.
set -euo pipefail
APP="${1:?usage: build_version.sh <app> <commit> [image]}"
WANT="${2:?commit}"
IMAGE="${3:-}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
CLONE="$GB_DATA/repos/$APP"
if [ ! -d "$CLONE/.git" ] && [ -f "$ROOT/apps/$APP/snapshot/manifest.json" ]; then
  # Some builders clone under the upstream repo's name (e.g. repos/paperless-ngx).
  CLONE="$GB_DATA/repos/$(python3 -c "import json,os;print(os.path.basename(json.load(open('$ROOT/apps/$APP/snapshot/manifest.json'))['repo']).removesuffix('.git'))")"
fi
[ -d "$CLONE/.git" ] || { echo "no clone at $CLONE (run the app's build_snapshot.sh once)" >&2; exit 1; }
sudo git -C "$CLONE" cat-file -e "$WANT^{commit}" 2>/dev/null || sudo git -C "$CLONE" fetch -q origin
COMMIT="$(sudo git -C "$CLONE" rev-parse "$WANT^{commit}")"
C12="${COMMIT:0:12}"
NAME="$APP@v-$C12"

read -r REF BASE < <(python3 - "$ROOT" "$APP" <<'PY'
import json, sys
root, app = sys.argv[1], sys.argv[2]
rows = json.load(open(f"{root}/apps/upstream_versions.json"))["apps"]
row = next((r for r in rows if r["slug"] == app), None)
print(row["reference_commit"], row["base_commit"]) if row else print("- -")
PY
)

FIX=none
PATCH_FILE=""
if [ "$REF" != "-" ]; then
  if sudo git -C "$CLONE" merge-base --is-ancestor "$REF" "$COMMIT"; then
    FIX=ancestor
  else
    PATCH_FILE="$(mktemp /tmp/gb-sweeperfix-XXXX.diff)"
    sudo git -C "$CLONE" diff --binary "$BASE" "$REF" > "$PATCH_FILE"
    FIX=applied
  fi
fi

echo "building $NAME (commit $COMMIT, image ${IMAGE:-default}, sweeper fix: $FIX)"
GB_COMMIT="$COMMIT" GB_IMAGE="$IMAGE" GB_SNAP_NAME="$NAME" GB_PATCH="$PATCH_FILE" \
  bash "$ROOT/apps/$APP/build_snapshot.sh"

SNAP="$GB_DATA/snapshots/$NAME"
[ -d "$SNAP/src" ] && [ -d "$SNAP/db" ] || { echo "builder did not produce $SNAP" >&2; exit 1; }
if [ -n "$IMAGE" ]; then echo "$IMAGE" | sudo tee "$SNAP/image" >/dev/null; fi
mkdir -p "$ROOT/apps/$APP/snapshot/versions"
python3 - "$ROOT/apps/$APP/snapshot/versions/$C12.json" <<PY
import json, sys, time
rec = {"app": "$APP", "commit": "$COMMIT", "snapshot": "$NAME", "image": "${IMAGE}" or None,
       "sweeper_reference": "$REF" if "$REF" != "-" else None,
       "sweeper_fix": "$FIX", "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
json.dump(rec, open(sys.argv[1], "w"), indent=1)
print(json.dumps(rec))
PY
[ -n "$PATCH_FILE" ] && rm -f "$PATCH_FILE"
echo "versioned base ready at $SNAP"
