#!/usr/bin/env bash
# Entrypoint for the Firefly III app container, replacing SWEeper's product-yarn.
# The DB is the separate `db` service, and starting never migrates or reseeds it.
#   serve            : assemble the runtime from /workspace/product and serve on :3000
#   seed             : assemble, migrate + seed Firefly, create the owner, then exit
#   taskseed <file>  : assemble, then run a task seed (apps/firefly-iii/seeds/<task>.php)
# DB settings go into the runtime copy's .env in /tmp, never into /workspace/product.
set -euo pipefail

SRC=/workspace/product
APP_ROOT=/tmp/firefly-app
PORT=3000

assemble_runtime() {
  rm -rf "$APP_ROOT"
  mkdir -p "$APP_ROOT"
  tar -C "$SRC" --exclude=./.git --exclude=./vendor --exclude=./node_modules \
    --exclude=./frontend/node_modules --exclude=./.env -cf - . | tar -C "$APP_ROOT" -xf -
  # SWEeper's image keeps vendor/ in /opt/product-deps; the official release images
  # (fireflyiii/core:version-<x.y.z>, used by versioned bases) in /var/www/html.
  local vendor=/opt/product-deps/vendor
  [ -d "$vendor" ] || vendor=/var/www/html/vendor
  cp -a "$vendor" "$APP_ROOT/vendor"
  cp /opt/glassbox/router.php "$APP_ROOT/public/glassbox-router.php"
  mkdir -p "$APP_ROOT"/storage/framework/{cache,sessions,views} "$APP_ROOT"/storage/{logs,upload,export} \
    "$APP_ROOT/bootstrap/cache"
  chmod -R a+rwX "$APP_ROOT/storage" "$APP_ROOT/bootstrap/cache"
  cat > "$APP_ROOT/.env" <<ENV
APP_ENV=local
APP_DEBUG=false
APP_KEY=SomeRandomStringOf32CharsExactly
APP_URL=http://firefly:3000
APP_NAME=FireflyIII
SITE_OWNER=tess.holm@test.com
DEFAULT_LANGUAGE=en_US
DEFAULT_LOCALE=equal
TZ=UTC
TRUSTED_PROXIES=**
LOG_CHANNEL=stack
APP_LOG_LEVEL=notice
DB_CONNECTION=mysql
DB_HOST=${GB_DB_HOST}
DB_PORT=3306
DB_DATABASE=${GB_DB_NAME}
DB_USERNAME=${GB_DB_USER}
DB_PASSWORD=${GB_DB_PASSWORD}
CACHE_DRIVER=file
SESSION_DRIVER=file
QUEUE_DRIVER=sync
MAIL_MAILER=log
MAIL_FROM=tess.holm@test.com
SEND_REGISTRATION_MAIL=false
DISABLE_FRAME_HEADER=true
DISABLE_CSP_HEADER=true
COOKIE_SECURE=false
FIREFLY_III_LAYOUT=v1
ENV
  (cd "$APP_ROOT" && php artisan package:discover --ansi >/dev/null 2>&1 || true)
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
    php artisan firefly-iii:create-database || true
    php artisan migrate --seed --force
    php artisan firefly-iii:upgrade-database || true
    php -d memory_limit=512M /opt/glassbox/bootstrap_user.php
    ;;
  taskseed)
    assemble_runtime
    bash /opt/glassbox/seed_runner.sh "${2:?seed file}"
    ;;
  *)
    echo "usage: start.sh serve|seed|taskseed <file>" >&2; exit 2 ;;
esac
