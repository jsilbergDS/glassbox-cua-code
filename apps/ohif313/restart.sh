#!/usr/bin/env bash
# Rebuild-and-restart hook: deletes the "build is of this source" marker, so the app's entrypoint
# (start.sh) always rebuilds the edited viewer source with rspack, then restarts only the app
# service and waits for the health check.
# Exits nonzero with the build/app log tail on failure; restart_app passes that back to the agent.
# Called by apps/lib/episode.sh, which sets COMPOSE_PROJECT_NAME and EPISODE_DIR.
set -euo pipefail
: "${COMPOSE_PROJECT_NAME:?}" "${EPISODE_DIR:?}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/app.conf"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }
source "$HERE/../lib/health.sh"

sudo rm -f "$EPISODE_DIR/state/build/built"
since="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
compose restart --timeout 2 app >/dev/null 2>&1
# nginx starts only after the build; a failed build exits the container,
# which wait_healthy alone would only notice at HEALTH_TIMEOUT. Wait for the build to finish.
until compose logs --no-color --since "$since" app 2>/dev/null | grep -q 'build: [0-9]* s'; do
  if [ "$(compose ps -a --format '{{.State}}' app)" != running ]; then
    echo "app exited during the build" >&2
    compose logs --no-color --since "$since" app 2>&1 | sed 's/^app-1  *| //' \
      | grep -v '"GET \|"POST ' | tail -70 >&2 || true
    exit 1
  fi
  sleep 1
done
compose logs --no-color --since "$since" app 2>/dev/null | grep -o 'build: [0-9]* s' | tail -1
wait_healthy
