#!/usr/bin/env bash
# Rebuild-and-restart hook for gui_rw: compile the edited QuPath source in the episode's builder
# container, then restart QuPath in the display container (it loads the rebuilt jars at start) and wait until its window shows a slide.
# Unsaved work in QuPath is lost by the restart. Exits nonzero with the build output on failure;
# restart_app passes that back to the agent. Called by apps/lib/episode.sh.
set -euo pipefail
: "${COMPOSE_PROJECT_NAME:?}" "${EPISODE_DIR:?}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/app.conf"
docker exec "$COMPOSE_PROJECT_NAME-builder-1" /usr/local/bin/build-qupath.sh || exit 1
docker restart --time 2 "$COMPOSE_PROJECT_NAME-browser-1" >/dev/null
for _ in $(seq 1 $(( DISPLAY_TIMEOUT * 5 ))); do
  if docker exec "$COMPOSE_PROJECT_NAME-browser-1" xdotool search --onlyvisible --name "$DISPLAY_WINDOW" \
       windowfocus >/dev/null 2>&1; then
    echo "QuPath restarted"; exit 0
  fi
  sleep 0.2
done
echo "QuPath did not show its window after the restart:" >&2
docker logs --tail 40 "$COMPOSE_PROJECT_NAME-browser-1" >&2 || true
exit 1
