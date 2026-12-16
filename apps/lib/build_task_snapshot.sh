#!/usr/bin/env bash
# Build the snapshot one task's episodes start from:
#   base app snapshot (the task's pinned version) -> task seed run through the app ->
#   settle (first request) -> $GB_DATA/snapshots/<app>@<task>/{src,db,manifest.json}
# and, in git, the spec's db_snapshot dump plus a manifest next to it.
# Agents see this source as their baseline, so final.diff holds only their edits.
#   build_task_snapshot.sh <task_id> [variant]
# With "variant", seeds the spec's variant (the same chore on other records, which task
# validation also checks) into <app>@<task>.variant and writes the dump next to the task's,
# as <task>.variant.sql.gz.
set -euo pipefail

TASK="${1:?usage: build_task_snapshot.sh <task_id> [variant]}"
VARIANT="${2:-}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
export PATH="$HOME/.local/bin:$PATH"

# Spec fields via the schema (validates the spec too).
eval "$(cd "$ROOT" && PYTHONPATH=. uv run -q python - "$TASK" "$VARIANT" <<'PY'
import shlex, sys
from tasks.schema import load_spec, spec_path
s = load_spec(spec_path(sys.argv[1]), check_files=False)
variant = len(sys.argv) > 2 and sys.argv[2] == "variant"
if variant and s.variant is None:
    sys.exit(f"{s.id} has no variant")
dump = s.db_snapshot.replace(".sql.gz", ".variant.sql.gz") if variant else s.db_snapshot
for k, v in {"APP": s.app_name, "COMMIT": s.app_commit, "DUMP_OUT": dump,
             "KIND": s.blocker.kind.value,
             "SEED_REL": s.variant.seed if variant else next(
                 (f"apps/{s.app_name}/seeds/{s.id}{ext}" for ext in (".php", ".sql", ".py", ".ts", ".js")
                  if __import__("os").path.exists(f"apps/{s.app_name}/seeds/{s.id}{ext}")),
                 f"apps/{s.app_name}/seeds/{s.id}.php")}.items():
    print(f"{k}={shlex.quote(v)}")
PY
)"
APP_DIR="$ROOT/apps/$APP"
BASE="$GB_DATA/snapshots/$APP"
SUFFIX="${VARIANT:+.variant}"
OUT="$GB_DATA/snapshots/$APP@$TASK$SUFFIX"
SEED="$ROOT/$SEED_REL"
source "$APP_DIR/app.conf"   # HEALTH_*, DB_DUMP
export EPISODE_DIR="$GB_DATA/episodes/$APP/tsnap-$TASK${VARIANT:+-v}"
export COMPOSE_PROJECT_NAME="gb-$APP-tsnap-$TASK${VARIANT:+-v}"
compose() { docker compose -f "$APP_DIR/compose.yml" "$@"; }
source "$ROOT/apps/lib/health.sh"

# The task's version: the app's base snapshot if the spec pins its commit, otherwise the
# versioned base built by apps/lib/build_version.sh (one pinned version per task).
base_commit="$(python3 -c "import json;print(json.load(open('$BASE/manifest.json'))['commit'])")"
if ! { [ "$base_commit" = "$COMMIT" ] || [[ "$base_commit" == "$COMMIT"* ]]; }; then
  BASE="$GB_DATA/snapshots/$APP@v-${COMMIT:0:12}"
  [ -f "$BASE/manifest.json" ] \
    || { echo "no versioned base for $COMMIT: run apps/lib/build_version.sh $APP $COMMIT [image]" >&2; exit 1; }
  base_commit="$(python3 -c "import json;print(json.load(open('$BASE/manifest.json'))['commit'])")"
  [[ "$base_commit" == "$COMMIT"* ]] || { echo "versioned base is $base_commit, not $COMMIT" >&2; exit 1; }
fi
# The version's image and shared deps apply to this build and to the task snapshot.
if [ -f "$BASE/image" ]; then export APP_IMAGE="$(cat "$BASE/image")"; fi
if [ -f "$BASE/deps" ]; then export APP_DEPS="$(cat "$BASE/deps")"; fi

compose down --volumes >/dev/null 2>&1 || true
sudo rm -rf "$EPISODE_DIR" "$OUT"
mkdir -p "$EPISODE_DIR"
sudo cp -a "$BASE/src" "$EPISODE_DIR/src"
sudo cp -a "$BASE/db" "$EPISODE_DIR/db"
if [ -d "$BASE/state" ]; then sudo cp -a "$BASE/state" "$EPISODE_DIR/state"; fi

# 1. Task data, written through the app's own models.
# Everything the app needs before it can start: the DB plus any broker or search index
# (Paperless's Redis broker, Karakeep's Meilisearch). Not the app itself.
DEPS="$(compose config --services | grep -v -x -e app -e browser -e shell | tr '\n' ' ')"
compose up -d --wait $DEPS
if [ -f "$SEED" ]; then
  compose run --rm --no-deps -v "$APP_DIR/seeds:/opt/gbseeds:ro" app taskseed "/opt/gbseeds/$(basename "$SEED")"
fi

# 2. Settle: first request writes the app's lazy defaults now, not during the episode.
compose up -d --no-deps app
wait_healthy
# Optional per-app settle step (apps/<app>/hooks.sh: snapshot_settle), e.g. Karakeep waits
# until its search index holds every bookmark before the snapshot is taken.
if [ -f "$APP_DIR/hooks.sh" ]; then
  source "$APP_DIR/hooks.sh"
  if declare -F snapshot_settle >/dev/null; then snapshot_settle; fi
fi
compose stop --timeout 10 app

# 3. Dump for git, clean shutdown, copy out. A DB server is dumped with DB_DUMP inside its
# container; a SQLite app (DB_FILE in $EPISODE_DIR/db) is dumped from the file.
mkdir -p "$(dirname "$ROOT/$DUMP_OUT")"
if [ -n "${DB_DUMP:-}" ]; then
  compose exec -T db $DB_DUMP | gzip -n > "$ROOT/$DUMP_OUT"
elif [ -n "${DB_FILE:-}" ]; then
  sudo python3 - "$EPISODE_DIR/db/$DB_FILE" <<'PY' | gzip -n > "$ROOT/$DUMP_OUT"
import sqlite3, sys
con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
for line in con.iterdump():
    print(line)
PY
else
  echo "app.conf sets neither DB_DUMP nor DB_FILE" >&2; exit 1
fi
compose stop --timeout 30 $DEPS
sudo mkdir -p "$OUT"
sudo cp -a "$EPISODE_DIR/src" "$OUT/src"
sudo cp -a "$EPISODE_DIR/db" "$OUT/db"
if [ -d "$EPISODE_DIR/state" ]; then sudo cp -a "$EPISODE_DIR/state" "$OUT/state"; fi
for f in image deps; do if [ -f "$BASE/$f" ]; then sudo cp "$BASE/$f" "$OUT/$f"; fi; done
compose down --volumes >/dev/null 2>&1
sudo rm -rf "$EPISODE_DIR"

sha() { [ -f "$1" ] && sha256sum "$1" | cut -c1-64 || echo null; }
manifest="${ROOT}/${DUMP_OUT%.sql.gz}.manifest.json"
python3 - "$BASE/manifest.json" "$manifest" <<PY
import json, sys
base = json.load(open(sys.argv[1]))
out = {"task": "$TASK", "variant": bool("$VARIANT"), "app": "$APP", "base": base,
       "blocker_kind": "$KIND",
       "seed": "$SEED_REL", "seed_sha256": "$(sha "$SEED")",
       "dump": "$DUMP_OUT", "dump_sha256": "$(sha "$ROOT/$DUMP_OUT")"}
json.dump(out, open(sys.argv[2], "w"), indent=1)
PY
sudo cp "$manifest" "$OUT/manifest.json"
echo "task snapshot ready at $OUT"
