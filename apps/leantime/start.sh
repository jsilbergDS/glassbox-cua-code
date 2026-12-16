#!/usr/bin/env bash
# Entrypoint for the Leantime app container, replacing SWEeper's product-yarn.
# Differences from SWEeper's: the DB is the separate `db` service, and starting
# never drops or reseeds the DB (so restart_app keeps the agent's progress).
#   serve : assemble the runtime from /workspace/product and serve on :3000
#   seed  : assemble, install Leantime and load the base seed, then exit
#   taskseed <file> : assemble, then run a task seed (apps/leantime/seeds/*.php), then exit
# The DB config goes to the runtime copy in /tmp, never into /workspace/product,
# so the source tree the agent sees carries no DB credentials.
set -euo pipefail

SRC=/workspace/product
APP_ROOT=/tmp/leantime-app
PORT=3000

assemble_runtime() {
  rm -rf "$APP_ROOT"
  mkdir -p "$APP_ROOT"
  tar -C "$SRC" --exclude=./.git --exclude=./vendor --exclude=./node_modules \
    --exclude=./public/dist --exclude=./config/.env --exclude=./.env -cf - . \
    | tar -C "$APP_ROOT" -xf -
  cp -a /opt/product-deps/vendor "$APP_ROOT/vendor"
  mkdir -p "$APP_ROOT/public/dist"
  cp -a /opt/product-deps/frontend-dist/. "$APP_ROOT/public/dist/"
  cp /opt/glassbox/router.php "$APP_ROOT/public/glassbox-router.php"
  mkdir -p "$APP_ROOT"/storage/framework/{cache,sessions,views} "$APP_ROOT/storage/logs" \
    "$APP_ROOT/userfiles" "$APP_ROOT/public/userfiles"
  chmod -R a+rwX "$APP_ROOT/storage" "$APP_ROOT/userfiles" "$APP_ROOT/public/userfiles"
  mkdir -p "$APP_ROOT/config"
  cat > "$APP_ROOT/config/.env" <<EOF
LEAN_APP_URL = '${LEAN_APP_URL}'
LEAN_APP_DIR = ''
LEAN_DEBUG = 0
LEAN_DB_HOST = '${LEAN_DB_HOST}'
LEAN_DB_USER = '${MARIADB_USER}'
LEAN_DB_PASSWORD = '${MARIADB_PASSWORD}'
LEAN_DB_DATABASE = '${MARIADB_DATABASE}'
LEAN_DB_PORT = '3306'
LEAN_SESSION_PASSWORD = 'dev-only-leantime-session-password-32b'
LEAN_SESSION_EXPIRATION = 480
LEAN_SITENAME = 'Leantime'
LEAN_LANGUAGE = 'en-US'
LEAN_DEFAULT_TIMEZONE = 'UTC'
LEAN_LOG_CHANNELS = 'stderr'
EOF
  cp "$APP_ROOT/config/.env" "$APP_ROOT/.env"
}

case "${1:-serve}" in
  serve)
    assemble_runtime
    cd "$APP_ROOT/public"
    exec php -d memory_limit=512M -S "0.0.0.0:${PORT}" -t "$APP_ROOT/public" \
      "$APP_ROOT/public/glassbox-router.php"
    ;;
  seed)
    assemble_runtime
    cd "$APP_ROOT"
    php -d memory_limit=512M /opt/glassbox/seed.php
    ;;
  taskseed)
    assemble_runtime
    cd "$APP_ROOT"
    php -d memory_limit=512M /opt/glassbox/seed_runner.php "${2:?seed file}"
    ;;
  *)
    echo "usage: start.sh serve|seed|taskseed <file>" >&2; exit 2 ;;
esac
