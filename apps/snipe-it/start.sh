#!/usr/bin/env bash
# Entrypoint for the Snipe-IT app container, in place of SWEeper-Bench's
# product-yarn (which starts a MariaDB inside the container and reinstalls on every start).
# Never migrates, drops or reseeds the DB in `serve` (restart_app keeps the agent's progress).
# DB credentials and APP_KEY come from the environment (compose.yml) and are written only to
# the runtime copy's .env in /tmp, never into /workspace/product.
#   serve : copy /workspace/product to /tmp/snipeit-app with the image's prebuilt vendor/
#           (composer.lock at the reference commit == the image's) and run php -S on :3000
#   seed  : same runtime, then migrate + base seed (admin tess.holm + a little data), exit
#   taskseed <file> : same runtime, then run a task seed (apps/snipe-it/seeds/<task>.php), exit
# Images (pinned versions): the SWEeper-Bench image keeps its prebuilt vendor/ in
# /opt/product-deps; the official snipe/snipe-it:<version> images keep it in /var/www/html.
# Either is used only when its composer.lock equals the source's (warned otherwise).
set -euo pipefail
SRC=/workspace/product
APP_ROOT=/tmp/snipeit-app
PORT=3000
# The SWEeper image bakes APP_URL=http://127.0.0.1:13200 and its own DB/user settings into
# the environment; real env vars beat .env in Laravel, so drop/override them here.
unset MARIADB_DATABASE MARIADB_USER MARIADB_PASSWORD SNIPEIT_ADMIN_USERNAME SNIPEIT_ADMIN_PASSWORD \
  SNIPEIT_NULL_USERNAME SNIPEIT_NULL_PASSWORD
export APP_URL="$GB_APP_URL"

assemble_runtime() {
  rm -rf "$APP_ROOT"
  mkdir -p "$APP_ROOT"
  tar -C "$SRC" --exclude=./.git --exclude=./vendor --exclude=./node_modules --exclude=./.env \
    -cf - . | tar -C "$APP_ROOT" -xf -
  local deps=/opt/product-deps
  [ -d "$deps/vendor" ] || deps=/var/www/html
  if ! cmp -s "$deps/composer.lock" "$SRC/composer.lock"; then
    echo "start.sh: warning: $deps/composer.lock differs from the source's composer.lock" >&2
  fi
  cp -a "$deps/vendor" "$APP_ROOT/vendor"
  cp /opt/glassbox/router.php "$APP_ROOT/public/glassbox-router.php"
  mkdir -p "$APP_ROOT"/storage/app/{private,public} "$APP_ROOT"/storage/framework/{cache,sessions,views} \
    "$APP_ROOT/storage/logs" "$APP_ROOT/bootstrap/cache" "$APP_ROOT/public/uploads"
  # Passport (API tokens): a fixed test-only key pair, so tokens survive restarts.
  install -m 600 /opt/glassbox/keys/oauth-private.key "$APP_ROOT/storage/oauth-private.key"
  install -m 600 /opt/glassbox/keys/oauth-public.key "$APP_ROOT/storage/oauth-public.key"
  chmod -R a+rwX "$APP_ROOT/storage" "$APP_ROOT/bootstrap/cache" "$APP_ROOT/public/uploads"
  # Sessions are files in the runtime copy: restart_app logs
  # the browser out unless "Remember Me" was ticked (remember_token is in the DB). The
  # cookie driver doesn't work here (Snipe-IT never sends the data cookie).
  cat > "$APP_ROOT/.env" <<ENV
APP_ENV=production
APP_DEBUG=false
APP_KEY=${GB_APP_KEY}
APP_URL=${GB_APP_URL}
APP_TIMEZONE=UTC
APP_LOCALE=en-US
APP_FORCE_TLS=false
APP_TRUSTED_PROXIES=127.0.0.1
MAX_RESULTS=500
PRIVATE_FILESYSTEM_DISK=local
PUBLIC_FILESYSTEM_DISK=local_public
DB_CONNECTION=mysql
DB_HOST=${GB_DB_HOST}
DB_PORT=3306
DB_DATABASE=${GB_DB_NAME}
DB_USERNAME=${GB_DB_USER}
DB_PASSWORD=${GB_DB_PASSWORD}
DB_PREFIX=null
DB_CHARSET=utf8mb4
DB_COLLATION=utf8mb4_unicode_ci
MAIL_MAILER=log
MAIL_FROM_ADDR=tess.holm@test.com
MAIL_FROM_NAME=Snipe-IT
MAIL_REPLYTO_ADDR=tess.holm@test.com
MAIL_REPLYTO_NAME=Snipe-IT
IMAGE_LIB=gd
SESSION_DRIVER=file
SESSION_LIFETIME=12000
SECURE_COOKIES=false
CACHE_DRIVER=file
QUEUE_CONNECTION=sync
LOG_CHANNEL=stderr
APP_LOG_LEVEL=warning
ALLOW_IFRAMING=true
ENABLE_CSP=false
ENV
}

case "${1:-serve}" in
  serve)
    assemble_runtime
    cd "$APP_ROOT/public"
    # Several workers: Snipe-IT pages fire parallel XHRs (tables load from /api/v1).
    export PHP_CLI_SERVER_WORKERS=4
    exec php -d memory_limit=512M -d opcache.enable_cli=1 -d upload_max_filesize=25M \
      -d post_max_size=25M -S "0.0.0.0:${PORT}" -t "$APP_ROOT/public" "$APP_ROOT/public/glassbox-router.php"
    ;;
  seed)
    assemble_runtime
    cd "$APP_ROOT"
    php artisan migrate --force --no-interaction
    php artisan db:seed --class='Database\Seeders\SettingsSeeder' --force --no-interaction
    php artisan passport:client --personal --name='Snipe-IT Personal Access Client' --no-interaction
    php artisan snipeit:create-admin --first_name=Tess --last_name=Holm \
      --email=tess.holm@test.com --username=tess.holm --password='duneCrest4!'
    php -d memory_limit=512M /opt/glassbox/seed.php
    ;;
  taskseed)
    assemble_runtime
    cd "$APP_ROOT"
    php -d memory_limit=512M "${2:?seed file}"
    ;;
  *) echo "usage: start.sh serve|seed|taskseed <file>" >&2; exit 2 ;;
esac
