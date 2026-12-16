#!/usr/bin/env bash
# Entrypoint for the Karakeep (Hoarder at the base commit) app container, in place of the
# SWEeper-Bench image's product-container-entrypoint / product-yarn.
# Differences from SWEeper's `product-yarn start`: data lives in /data ($EPISODE_DIR/db,
# outside the source tree), the workers (crawler, inference, search indexing) run too, and
# starting never drops or reseeds the DB (restart keeps the agent's progress).
#   serve : sync the runtime from /workspace/product, run migrations, start the workers in
#           the background and `next dev` (webpack) on :3000
#   sync  : sync only, print the changed paths, restart the workers if their code changed
#           (soft restart: the running next dev recompiles changed modules on request)
#   seed  : sync, migrate, load the base seed (seed.ts), exit
#   taskseed <file> : sync, migrate, run one task seed (apps/karakeep/seeds/<id>.ts), exit
#
# Versions (tasks pin later upstream commits, run on glassbox/karakeep:<commit12> dev images
# with the same /opt/product-deps layout, apps/karakeep/snapshot/versions/):
# the workspace scope (@hoarder -> @karakeep, renamed upstream in April 2025) is detected from
# packages/db/package.json and seed imports are rewritten to it; patch_deps only touches a
# dep that is installed; the queue DB migration runs where this version defines it.
#
# Runtime = /opt/product-deps, the image's install (pnpm, node-linker=hoisted). Its sources
# are SWEeper's base commit e1feece; against the reference commit 12d3371 only
# packages/trpc/routers/bookmarks{,.test}.ts (the fix) and pnpm-lock.yaml differ (SWEeper
# re-resolved the lockfile when installing). So node_modules is reused as-is; the lockfile
# is kept as installed (excluded from the sync). The episode source is
# synced INTO the runtime in place (container writable layer): workspace links
# (@hoarder/* -> ../../packages/*) then resolve to the agent's code and .next survives
# `compose restart`. Nothing is written into /workspace/product.
set -euo pipefail

SRC=/workspace/product
RT=/opt/product-deps
PORT="${PORT:-3000}"
export DATA_DIR="${DATA_DIR:-/data}"
export HOST=0.0.0.0 PORT NEXT_TELEMETRY_DISABLED=1 PUPPETEER_SKIP_DOWNLOAD=true
export PATH="$RT/node_modules/.bin:$PATH"
TSX="$RT/node_modules/.bin/tsx"
CHANGED=/tmp/gb-sync-changed
WORKERS_PIDFILE=/tmp/gb-workers.pid

sync_runtime() {
  # --delete removes files the agent deleted; excluded paths are never deleted.
  rsync -a --delete --out-format='%n' \
    --exclude=.git --exclude=node_modules --exclude=.next --exclude=.turbo \
    --exclude=/pnpm-lock.yaml --exclude='.gb-*' \
    "$SRC/" "$RT/" | sed 's/^deleting //' | grep -v '/$' > "$CHANGED" || true
  echo "start.sh: synced $(wc -l < "$CHANGED") changed path(s)" >&2
}

# SWEeper installed the deps with a re-resolved lockfile and never ran the workers. In it,
# unicorn-magic 0.3.0 (via execa 9 -> npm-run-path, imported by the crawler) exports only an
# "import" condition, so the workers (CommonJS under tsx) fail with ERR_PACKAGE_PATH_NOT_EXPORTED.
# Add "default" conditions pointing at the same files (runtime only; idempotent).
patch_deps() {
  [ -f "$RT/node_modules/unicorn-magic/package.json" ] || return 0
  python3 - "$RT/node_modules/unicorn-magic/package.json" <<'PY'
import json, sys
p = sys.argv[1]
d = json.load(open(p))
e = d.get("exports", {})
if isinstance(e.get("node"), dict) and "default" not in e["node"]:
    e["node"]["default"] = e["node"]["import"]
    e["default"]["default"] = e["default"]["import"]
    json.dump(d, open(p, "w"), indent=1)
PY
}

# next dev (webpack) compiles each route on its first request (5-15 s each). Once /signin
# answers, request the main routes once in the background so the agent's first visits are
# fast. Unauthenticated requests redirect to /signin but still compile the route.
prewarm() {
  (
    until curl -s -o /dev/null --max-time 120 "http://127.0.0.1:$PORT/signin"; do sleep 1; done
    for r in /api/auth/providers /api/trpc/users.whoami /dashboard/bookmarks \
             /dashboard/lists /dashboard/lists/x /dashboard/tags /dashboard/tags/x \
             /dashboard/search /dashboard/favourites /dashboard/archive \
             /dashboard/preview/x /dashboard/settings /dashboard/admin /dashboard/cleanups /; do
      curl -s -o /dev/null --max-time 180 "http://127.0.0.1:$PORT$r" || true
    done
    echo "start.sh: prewarm done" >&2
  ) >>/proc/1/fd/1 2>&1 </dev/null &
}

migrate() {
  mkdir -p "$DATA_DIR"
  (cd "$RT/packages/db" && "$TSX" migrate.ts)
  # Older versions keep the liteque queue in packages/shared/queues.ts; later ones create it
  # when the workers start.
  if [ -f "$RT/packages/shared/queues.ts" ] && grep -q runQueueDBMigrations "$RT/packages/shared/queues.ts"; then
    (cd "$RT/packages/shared" && "$TSX" -e 'import { runQueueDBMigrations } from "./queues"; runQueueDBMigrations();')
  elif [ -f "$RT/packages/shared-server/src/queues.ts" ] && grep -q "export async function prepareQueue" "$RT/packages/shared-server/src/queues.ts"; then
    # 2025-06+: the queue is a plugin (liteque); prepareQueue() creates its tables.
    # (A file, not tsx -e: the eval runs as CommonJS and would load a second copy of the
    # plugin registry.)
    printf 'import { loadAllPlugins, prepareQueue } from "%s/shared-server";\nawait loadAllPlugins();\nawait prepareQueue();\nprocess.exit(0);\n' "$(scope)" > "$RT/apps/workers/.gb-prepare-queue.ts"
    (cd "$RT/apps/workers" && "$TSX" .gb-prepare-queue.ts)
    rm -f "$RT/apps/workers/.gb-prepare-queue.ts"
  fi
}

# The workspace package scope of this version: @hoarder (to 2025-04) or @karakeep.
scope() { python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["name"].split("/")[0])' "$RT/packages/db/package.json"; }

# Copy a seed script next to workspace code that imports the packages, with its @hoarder/
# imports rewritten to this version's scope, and run it with tsx. SWEeper's image: from
# packages/trpc. Our dev images (marked by /opt/product-deps/.gb-install) keep
# the version's own tsx (4.7 in 2024-25), which can't import the CommonJS-compiled
# workspace packages from an ESM package like trpc: run from apps/workers (CommonJS), where
# the workers' own imports work.
run_seed() {
  local dir="$RT/packages/trpc" dst sc
  [ -f "$RT/.gb-install" ] && dir="$RT/apps/workers"
  dst="$dir/.gb-seed-$$.ts"
  sc="$(scope)"
  sed "s#\\(['\"]\\)@hoarder/#\\1$sc/#g" "$1" > "$dst"
  # Later versions (2025-06+) moved the queues to packages/shared-server.
  if [ ! -f "$RT/packages/shared/queues.ts" ] && [ -d "$RT/packages/shared-server" ]; then
    sed -i "s#$sc/shared/queues#$sc/shared-server#g" "$dst"
  fi
  # Smart lists (2025-01) made bookmarkLists.type required (manual|smart, no default):
  # seeds written for the base version create manual lists.
  if grep -q 'enum: \["manual", "smart"\]' "$RT/packages/db/schema.ts"; then
    sed -i 's#db\.insert(bookmarkLists)\.values({#db.insert(bookmarkLists).values({ type: "manual",#' "$dst"
  fi
  (cd "$dir" && "$TSX" "$dst") || { rm -f "$dst"; return 1; }
  rm -f "$dst"
}

# Workers in a supervising loop (own process group, so a soft restart can kill the whole
# tsx tree). Output goes to the container log (PID 1's stdout, so workers restarted from a
# `compose exec` keep logging after the exec ends) with a [workers] prefix.
start_workers() {
  setsid bash -c '
    cd '"$RT"'/apps/workers
    while true; do
      '"$TSX"' index.ts 2>&1 | sed -u "s/^/[workers] /"
      echo "[workers] exited; restarting in 2 s"
      sleep 2
    done' >>/proc/1/fd/1 2>&1 </dev/null &
  echo $! > "$WORKERS_PIDFILE"
}

restart_workers() {
  local pid
  pid="$(cat "$WORKERS_PIDFILE" 2>/dev/null || true)"
  [ -n "$pid" ] && kill -TERM -- "-$pid" 2>/dev/null || true
  sleep 0.5
  start_workers
}

case "${1:-serve}" in
  serve)
    sync_runtime
    patch_deps
    migrate
    start_workers
    prewarm
    cd "$RT/apps/web"
    exec "$RT/node_modules/.bin/next" dev -H 0.0.0.0 -p "$PORT"
    ;;
  sync)
    sync_runtime
    # New migrations: apply them (drizzle migrate is a no-op otherwise).
    if grep -qE '^packages/(db/drizzle|queue)/' "$CHANGED"; then migrate >&2; fi
    # The workers import apps/workers and packages/{db,queue,shared}.
    if grep -qE '^(apps/workers|packages/(db|queue|shared))/' "$CHANGED"; then
      echo "start.sh: worker code changed, restarting the workers" >&2
      restart_workers
    fi
    cat "$CHANGED"
    ;;
  seed)
    if [ -e "$DATA_DIR/db.db" ]; then echo "refusing to seed: $DATA_DIR/db.db exists" >&2; exit 1; fi
    sync_runtime
    migrate
    # The seed imports the workspace packages, so it runs from inside the runtime tree.
    run_seed /opt/glassbox/seed.ts
    ;;
  taskseed)
    # A task's extra data (apps/lib/build_task_snapshot.sh), on top of the seeded base DB.
    [ -f "${2:-}" ] || { echo "usage: start.sh taskseed <seed.ts>" >&2; exit 2; }
    [ -e "$DATA_DIR/db.db" ] || { echo "taskseed: no base DB in $DATA_DIR" >&2; exit 1; }
    sync_runtime
    patch_deps
    migrate
    run_seed "$2"
    ;;
  *)
    echo "usage: start.sh serve|sync|seed|taskseed <file>" >&2; exit 2 ;;
esac
