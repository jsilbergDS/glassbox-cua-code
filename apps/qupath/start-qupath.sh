#!/usr/bin/env bash
# Start Xvfb, a minimal window manager (openbox, so QuPath's main window can be maximized
# and dialogs get focus), then QuPath on SLIDE (or PROJECT) filling the screen.
# With PROJECT and no SLIDE, open the first slide mounted at /slides (by name; episodes with one
# slide: the project holds that one image, named after the file).
# /appjars (optional, read-only): QuPath module jars rebuilt from edited source (gui_rw:
# apps/qupath/build-qupath.sh; exams on a changed QuPath: the practice run's jars). They replace
# the release jars of the same name; the release set is restored first on every start, so a
# module the agent reverted goes back to the release jar.
set -euo pipefail
LIB=/opt/qupath/lib/app
if [ ! -d "$LIB.orig" ]; then
  mkdir -p "$LIB.orig" && cp -a "$LIB"/qupath-*.jar "$LIB.orig"/
fi
cp -a "$LIB.orig"/qupath-*.jar "$LIB"/
if ls /appjars/qupath-*.jar >/dev/null 2>&1; then
  for j in /appjars/qupath-*.jar; do
    [ -f "$LIB/$(basename "$j")" ] && cp "$j" "$LIB/" && echo "start-qupath: using rebuilt $(basename "$j")"
  done
fi
# A restarted container (restart_app) keeps the last Xvfb's lock files.
rm -f /tmp/.X0-lock /tmp/.X11-unix/X0
Xvfb :0 -screen 0 "${WIDTH}x${HEIGHT}x24" -nolisten tcp &
for _ in $(seq 1 50); do xdotool getdisplaygeometry >/dev/null 2>&1 && break; sleep 0.1; done
openbox &
# Software rendering for JavaFX (no GPU in the container).
export JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:-} -Dprism.order=sw -Xmx${QUPATH_XMX:-4g}"
if [ -n "${PROJECT:-}" ] && [ -z "${SLIDE:-}" ]; then
  SLIDE="$(basename "$(ls /slides/*.tif | sort | head -1)")"
fi
args=(-q)
[ -n "${PROJECT:-}" ] && args+=(--project "$PROJECT")
[ -n "${SLIDE:-}" ] && args+=(--image "$SLIDE")
# QuPath relaunches on the same project if it exits (for example killed for running out of memory),
# the way a user would reopen it: the display container, and so the episode, stays up. Unsaved work
# is lost. Saved work is on disk in the project.
maximize() {
  for _ in $(seq 1 600); do
    if xdotool search --onlyvisible --name '^QuPath' >/dev/null 2>&1; then
      sleep 1; wmctrl -r QuPath -b add,maximized_vert,maximized_horz; return
    fi
    sleep 0.2
  done
}
n=0
while true; do
  /opt/qupath/bin/QuPath "${args[@]}" &
  qp=$!
  maximize
  rc=0; wait "$qp" || rc=$?
  n=$((n+1))
  echo "start-qupath: QuPath exited (status $rc); relaunch $n"
  sleep 1
done
