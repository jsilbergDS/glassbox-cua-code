#!/bin/sh
# Entrypoint for the HealthAdminBench portals. `serve` copies /workspace/product (the source the
# agent sees, without node_modules/.next) to /srv/app, where the shared built node_modules is
# mounted read-only (a symlink won't do: Turbopack refuses node_modules outside the project root),
# runs `next build` (so source edits take effect on restart_app) and starts `next start` on :3002.
set -eu
APP=/srv/app
find "$APP" -mindepth 1 -maxdepth 1 ! -name node_modules -exec rm -rf {} +
cd /workspace/product
tar --exclude=./node_modules --exclude=./.next -cf - . | tar -C "$APP" -xf -
cd "$APP"
case "${1:-serve}" in
  serve)
    ./node_modules/.bin/next build >/tmp/next-build.log 2>&1 || { tail -40 /tmp/next-build.log >&2; exit 1; }
    exec ./node_modules/.bin/next start -p 3002 -H 0.0.0.0 ;;
  *) echo "usage: start.sh serve" >&2; exit 2 ;;
esac
