#!/usr/bin/env bash
set -euo pipefail
# Rebuild-and-restart hook: restarts only the app service, then waits for a
# content-matching health check. Exits nonzero with the error text on failure; restart_app
# passes that back to the agent. Called with COMPOSE_PROJECT_NAME and EPISODE_DIR set.
: "${COMPOSE_PROJECT_NAME:?}" "${EPISODE_DIR:?}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/app.conf"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }
source "$HERE/../lib/health.sh"
since="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

if [ -n "$(compose ps --status running -q app 2>/dev/null)" ]; then
  compose restart --timeout 2 app >/dev/null 2>&1
else
  compose up -d --no-deps app >/dev/null 2>&1
fi
rc=0; wait_healthy || rc=$?
exit $rc
