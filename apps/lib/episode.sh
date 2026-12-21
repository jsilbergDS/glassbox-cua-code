#!/usr/bin/env bash
# Per-episode lifecycle for any app under apps/<app>/.
#   episode.sh <app> <episode_id> create <gui|gui_rw> [snapshot]
#   episode.sh <app> <episode_id> up|reset|restart|health|down|destroy
# Each episode gets its own copies of the snapshot source and DB datadir and its own
# Compose project (gb-<app>-<episode_id>), so episodes run in parallel. The condition
# picks the workspace: gui = browser only; gui_rw adds a no-network shell with the
# source mounted read-write.
# Snapshots live in $GB_DATA/snapshots/<app>/{src,db}; build them with
# apps/<app>/build_snapshot.sh. Workspace images: workspace/build.sh.
set -euo pipefail

APP="${1:?usage: episode.sh <app> <episode_id> <action> [condition]}"
EPISODE="${2:?episode id}"
ACTION="${3:?action}"
[[ "$EPISODE" =~ ^[a-z0-9][a-z0-9-]{0,40}$ ]] || { echo "bad episode id: $EPISODE" >&2; exit 2; }

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APP_DIR="$ROOT/apps/$APP"
GB_DATA="${GB_DATA:-/srv/glassbox}"
export EPISODE_DIR="$GB_DATA/episodes/$APP/$EPISODE"
export COMPOSE_PROJECT_NAME="gb-$APP-$EPISODE"
# shellcheck source=/dev/null
source "$APP_DIR/app.conf"   # HEALTH_URL, HEALTH_MATCH, HEALTH_TIMEOUT, START_URL
# Evaluation-side callers (eval/preserve.py) may allow a slower start, e.g. a frontend rebuild
# of the agent's patch on a busy server; episodes themselves keep the app's own timeout.
HEALTH_TIMEOUT="${GB_HEALTH_TIMEOUT:-$HEALTH_TIMEOUT}"
export START_URL

condition() { cat "$EPISODE_DIR/condition" 2>/dev/null || echo gui; }
# Which snapshot the episode starts from: the app's base, or <app>@<task> for a task.
snapshot() { cat "$EPISODE_DIR/snapshot" 2>/dev/null || echo "$APP"; }

# Per-version snapshots (one pinned app version per task) may name their own
# app image and shared deps dir. A snapshot dir can hold `image` (an image ref) and `deps`
# (a path); compose files read them as ${APP_IMAGE:-<default>} and ${APP_DEPS:-<default>}.
# Exported here so restart.sh and other child scripts see them too.
snapshot_env() {
  local d="$GB_DATA/snapshots/$(snapshot)"
  if [ -f "$d/image" ]; then export APP_IMAGE="$(cat "$d/image")"; else unset APP_IMAGE; fi
  if [ -f "$d/deps" ]; then export APP_DEPS="$(cat "$d/deps")"; else unset APP_DEPS; fi
  # QuPath: the image that rebuilds QuPath from source for restart_app.
  if [ -f "$d/builder" ]; then export QP_BUILDER_IMAGE="$(cat "$d/builder")"; else unset QP_BUILDER_IMAGE; fi
}
snapshot_env

compose() {
  local files=(-f "$APP_DIR/compose.yml" -f "$ROOT/workspace/compose.browser.yml")
  case "$(condition)" in
    gui)    ;;
    gui_rw) export SRC_MODE=rw; files+=(-f "$ROOT/workspace/compose.shell.yml") ;;
    *)      echo "bad condition: $(condition)" >&2; exit 2 ;;
  esac
  # Optional per-app workspace overlays (QuPath, OHIF, HealthAdminBench: the display or browser
  # set up for the app):
  # apps/<app>/workspace.browser.yml always, apps/<app>/workspace.shell.yml with a shell.
  if [ -f "$APP_DIR/workspace.browser.yml" ]; then files+=(-f "$APP_DIR/workspace.browser.yml"); fi
  if [ "$(condition)" != gui ] && [ -f "$APP_DIR/workspace.shell.yml" ]; then
    files+=(-f "$APP_DIR/workspace.shell.yml")
  fi
  # Optional study-specific shell overlay (HealthAdminBench clinic scope: read-only payer/fax portals).
  if [ "$(condition)" != gui ] && [ -n "${GB_SHELL_OVERLAY:-}" ]; then files+=(-f "$GB_SHELL_OVERLAY"); fi
  docker compose "${files[@]}" "$@"
}

copy_snapshot() {
  local cond snap SNAP
  cond="$(condition)"; snap="$(snapshot)"
  SNAP="$GB_DATA/snapshots/$snap"
  [[ "$snap" == "$APP" || "$snap" == "$APP@"* ]] || { echo "snapshot $snap is not for $APP" >&2; exit 2; }
  [ -d "$SNAP/src" ] && [ -d "$SNAP/db" ] || { echo "no snapshot at $SNAP" >&2; exit 1; }
  sudo rm -rf "$EPISODE_DIR"
  mkdir -p "$EPISODE_DIR"
  echo "$cond" > "$EPISODE_DIR/condition"
  echo "$snap" > "$EPISODE_DIR/snapshot"
  # cp -a keeps owners and modes: the datadir belongs to the DB container's mysql user.
  sudo cp -a "$SNAP/src" "$EPISODE_DIR/src"
  sudo cp -a "$SNAP/db" "$EPISODE_DIR/db"
  # Optional app state outside the DB (e.g. Paperless's stored documents and search
  # index). Never mounted into the agent shell.
  if [ -d "$SNAP/state" ]; then sudo cp -a "$SNAP/state" "$EPISODE_DIR/state"; fi
}

source "$ROOT/apps/lib/health.sh"   # wait_healthy

browser_ready() {
  # With no window manager, nothing gives Chromium keyboard focus: the agent's first
  # click would only focus the window and its first typing would be lost. Focus the
  # page window here so episodes start in the state a user's browser would be in.
  # Desktop apps shown in the display container instead of Chromium (QuPath) name their
  # window in app.conf (DISPLAY_WINDOW) and may need longer (DISPLAY_TIMEOUT, seconds).
  local tries=$(( ${DISPLAY_TIMEOUT:-20} * 5 ))
  for _ in $(seq 1 "$tries"); do
    compose exec -T browser xdotool search --sync --onlyvisible --name "${DISPLAY_WINDOW:- - Chromium\$}" \
      windowfocus --sync >/dev/null 2>&1 && return 0
    sleep 0.2
  done
  echo "browser window did not appear" >&2
  compose logs --no-color --tail 40 browser >&2 || true
  return 1
}

start_all() {
  # Everything except the app and the workspace: the DB, or for apps without a DB server
  # (Karakeep: SQLite) their broker / search index.
  local deps
  deps="$(compose config --services | grep -v -x -e app -e browser -e shell | tr '\n' ' ')"
  compose up -d --wait $deps
  # An empty HEALTH_URL: the app has no server (QuPath, a desktop app in the display
  # container); browser_ready's window check is its readiness check.
  compose up -d app && { [ -z "$HEALTH_URL" ] || wait_healthy; }
  if [ "$APP" = paperless ] && [[ "$(condition)" == gui_rw* ]]; then
    if ! grep -q 'bash /opt/glassbox/build-ui.sh' "$APP_DIR/restart.sh" ||
       ! compose exec -T app sh -ec 'test -s /opt/glassbox/build-ui.sh && test -x /opt/paperless-ui/node_modules/.bin/ng'; then
      echo "Paperless cannot rebuild Angular. Build the development image and check the restart hook." >&2
      return 1
    fi
  fi
  compose up -d && browser_ready
}

case "$ACTION" in
  create)
    COND="${4:?condition: gui|gui_rw}"
    [[ "$COND" =~ ^(gui|gui_rw)$ ]] || { echo "bad condition: $COND" >&2; exit 2; }
    mkdir -p "$EPISODE_DIR" && echo "$COND" > "$EPISODE_DIR/condition"
    echo "${5:-$APP}" > "$EPISODE_DIR/snapshot"
    snapshot_env
    copy_snapshot ;;
  up)      start_all ;;
  health)  [ -z "$HEALTH_URL" ] || wait_healthy ;;
  restart) bash "$APP_DIR/restart.sh" ;;
  # The old state is discarded, so kill instead of a clean shutdown.
  reset)   compose kill >/dev/null 2>&1 || true
           compose down --timeout 0 >/dev/null 2>&1 || true
           copy_snapshot
           start_all ;;
  down)    compose down --timeout 5 ;;
  destroy) compose down --timeout 5 --volumes >/dev/null 2>&1 || true
           sudo rm -rf "$EPISODE_DIR" ;;
  *)       echo "unknown action: $ACTION" >&2; exit 2 ;;
esac
