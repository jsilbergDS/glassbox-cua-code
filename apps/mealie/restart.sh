#!/usr/bin/env bash
# Rebuild-and-restart hook: rebuilds the frontend if frontend/ changed since
# the last build (nuxt generate, minutes; a no-op hash check otherwise), restarts only the
# app service (uvicorn re-imports the Python source), then waits for the health check.
# The DB and browser are untouched. Exits nonzero with the build error or the response
# text and the app's log tail on failure.
# Called by apps/lib/episode.sh (COMPOSE_PROJECT_NAME, EPISODE_DIR).
set -euo pipefail
: "${COMPOSE_PROJECT_NAME:?}" "${EPISODE_DIR:?}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/app.conf"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }
source "$HERE/../lib/health.sh"

# Build first, in the running container if there is one (else a one-off container), so a
# failed build comes back as its compiler output rather than as a health timeout.
if [ -n "$(compose ps -q --status running app 2>/dev/null)" ]; then
  build() { compose exec -T app bash /opt/glassbox/start.sh build; }
else
  build() { compose run --rm --no-deps -T app build; }
fi
if ! out="$(build 2>&1)"; then
  echo "frontend build failed (app not restarted; still serving the previous build)" >&2
  # webpack's output is mostly an asset table in ANSI colors: strip colors, show the errors.
  out="$(sed -e 's/\x1b\[[0-9;]*m//g' -e 's|/var/lib/glassbox-fe/work/|frontend/|g' <<<"$out")"
  if grep -q 'ERROR' <<<"$out"; then
    sed -n '/ERROR/,$p' <<<"$out" | grep -v '^[[:space:]]*at ' | head -n 60 >&2
  else
    tail -n 60 <<<"$out" >&2
  fi
  exit 1
fi

compose restart --timeout 2 app >/dev/null 2>&1
# A Python error kills uvicorn and the container exits; health.sh would then see "no
# response" and wait out HEALTH_TIMEOUT. Watch the container and fail as soon as it exits.
wait_healthy & hpid=$!
while kill -0 "$hpid" 2>/dev/null; do
  if [ -z "$(compose ps -q --status running app 2>/dev/null)" ]; then
    sleep 0.5; kill -0 "$hpid" 2>/dev/null || break
    kill "$hpid" 2>/dev/null || true; wait "$hpid" 2>/dev/null || true
    echo "app exited during startup" >&2
    echo "--- app log (last 30 lines)" >&2
    compose logs --no-color --tail 30 app >&2 || true
    exit 1
  fi
  sleep 0.5
done
wait "$hpid"
