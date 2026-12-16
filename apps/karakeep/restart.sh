#!/usr/bin/env bash
# Rebuild-and-restart hook. Restarts only the app; the DB and Meilisearch are
# untouched.
# Soft (default): sync the episode source into the runtime inside the running app container
#   (start.sh sync). The running `next dev` recompiles changed modules on the next request
#   (which wait_healthy makes for /signin); the workers are restarted by start.sh when
#   apps/workers or packages/{db,queue,shared} changed; new drizzle migrations are applied.
# Hard: `compose restart app` (start.sh serve: sync, migrate, workers, fresh `next dev`, whose
#   webpack compiles every route again on first request). Used when the app container isn't
#   running, when a change needs a fresh process (package.json, next/postcss/tailwind config,
#   tsconfig, .env files), when RESTART_MODE=hard, or when the soft restart leaves the app
#   unhealthy.
# Exits nonzero with the response text and the app's log tail on failure.
# Called by apps/lib/episode.sh (COMPOSE_PROJECT_NAME, EPISODE_DIR).
set -euo pipefail
: "${COMPOSE_PROJECT_NAME:?}" "${EPISODE_DIR:?}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/app.conf"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }
source "$HERE/../lib/health.sh"

HARD_RE='(^|/)package\.json$|(^|/)(next|postcss|tailwind)\.config\.|(^|/)tsconfig[^/]*\.json$|(^|/)\.env|(^|/)\.npmrc$'

hard() {
  if [ -n "$(compose ps -q --status running app 2>/dev/null)" ]; then
    compose restart --timeout 2 app >/dev/null 2>&1
  else
    compose up -d app >/dev/null 2>&1
  fi
  wait_healthy
}

if [ "${RESTART_MODE:-soft}" = hard ] || [ -z "$(compose ps -q --status running app 2>/dev/null)" ]; then
  hard; exit
fi
if ! changed="$(compose exec -T app bash /opt/glassbox/start.sh sync 2>/dev/null)"; then
  echo "restart: sync failed, doing a full restart" >&2
  hard; exit
fi
if grep -qE "$HARD_RE" <<<"$changed"; then
  echo "restart: config-level change, restarting next dev" >&2
  hard; exit
fi
[ -n "$changed" ] && sleep 1   # let next dev's watcher see the change before we request
if ! UNHEALTHY_GRACE_S=10 wait_healthy 2>/tmp/gb-karakeep-soft.$$; then
  echo "restart: unhealthy after soft restart, doing a full restart" >&2
  rm -f /tmp/gb-karakeep-soft.$$
  hard; exit
fi
rm -f /tmp/gb-karakeep-soft.$$
