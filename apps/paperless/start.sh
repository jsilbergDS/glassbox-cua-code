#!/usr/bin/env bash
# App entrypoint for Paperless-ngx episodes. Installs the episode's source
# (/workspace/product/src, which the agent may edit in gui_rw) into the image's runtime
# location, keeping the image's pre-built frontend, then hands over to the image's s6 init
# (migrations, web server, Celery worker, scheduler, consumer).
#   serve : install source, start everything
#   seed  : install source, migrate, create the test user, exit
#   taskseed <file.py> : install source, run a task seed with manage.py shell, reindex
set -euo pipefail
RUNTIME=/usr/src/paperless/src
FRONTEND=documents/static/frontend

install_source() {
  # Keep the image's built frontend once; the agent's tree has the Angular sources
  # (src-ui/), not the build output.
  if [ ! -d /opt/glassbox-frontend ]; then
    cp -a "$RUNTIME/$FRONTEND" /opt/glassbox-frontend
  fi
  find "$RUNTIME" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
  tar -C /workspace/product/src -cf - --exclude="./$FRONTEND" . | tar -C "$RUNTIME" -xf -
  mkdir -p "$RUNTIME/$(dirname "$FRONTEND")"
  cp -a /opt/glassbox-frontend "$RUNTIME/$FRONTEND"
  chown -R 1000:1000 "$RUNTIME"
  # If src-ui/ was edited (e.g. when booting a saved episode diff), rebuild en-US once.
  if [ "${1:-}" = "serve" ] && [ -f /opt/glassbox/build-ui.sh ] && [ -d /opt/paperless-ui/node_modules ]; then
    bash /opt/glassbox/build-ui.sh
    rm -rf "$RUNTIME/$FRONTEND/en-US"
    cp -a /opt/glassbox-frontend/en-US "$RUNTIME/$FRONTEND/en-US"
    chown -R 1000:1000 "$RUNTIME/$FRONTEND/en-US"
  fi
}

case "${1:-serve}" in
  serve)
    install_source serve
    exec /init ;;
  seed)
    install_source
    cd "$RUNTIME"
    for _ in $(seq 1 60); do python3 manage.py migrate --noinput && break; sleep 1; done
    DJANGO_SUPERUSER_PASSWORD='duneCrest4!' python3 manage.py createsuperuser --noinput \
      --username tess.holm --email tess.holm@test.com
    ;;
  taskseed)
    # Task data (apps/lib/build_task_snapshot.sh): run a Python seed file through the
    # app's own models with `manage.py shell` (its directory is importable, for shared
    # helpers), then rebuild the search index so seeded documents are searchable.
    SEED_FILE="${2:?usage: taskseed <file.py>}"
    install_source
    cd "$RUNTIME"
    PYTHONPATH="$(dirname "$SEED_FILE")${PYTHONPATH:+:$PYTHONPATH}" \
      python3 manage.py shell < "$SEED_FILE"
    python3 manage.py document_index reindex
    chown -R 1000:1000 /usr/src/paperless/data /usr/src/paperless/media
    ;;
  *) echo "unknown mode: $1" >&2; exit 2 ;;
esac
