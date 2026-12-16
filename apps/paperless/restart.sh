#!/usr/bin/env bash
# Rebuild-and-restart hook: restarts only the app service, which
# re-assembles the runtime from the episode's source, then waits for the health
# check. The DB and browser are untouched. Exits nonzero with the response text and
# the app's log tail on failure; restart_app passes that back to the agent.
# Called by apps/lib/episode.sh, which sets COMPOSE_PROJECT_NAME and EPISODE_DIR.
set -euo pipefail
: "${COMPOSE_PROJECT_NAME:?}" "${EPISODE_DIR:?}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/app.conf"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }
source "$HERE/../lib/health.sh"

# Rebuild Angular frontend first if src-ui/ changed, so compiler errors fail fast and
# return directly to the agent instead of timing out on health checks.
if [ -f "$HERE/build-ui.sh" ]; then
  compose exec -T app bash /opt/glassbox/build-ui.sh
fi
compose restart --timeout 2 app >/dev/null 2>&1
wait_healthy
