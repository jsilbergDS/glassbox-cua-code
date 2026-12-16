#!/usr/bin/env bash
# restart_app: restart only the app service (re-copies the source and runs `next build`, ~30 s),
# then wait for health. The browser, and with it the app state in localStorage, is untouched.
set -euo pipefail
: "${COMPOSE_PROJECT_NAME:?}" "${EPISODE_DIR:?}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/app.conf"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }
source "$HERE/../lib/health.sh"
compose restart --timeout 3 app >/dev/null 2>&1
wait_healthy
