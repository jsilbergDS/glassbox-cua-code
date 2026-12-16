#!/usr/bin/env bash
# Push this repo to the Docker host. Snapshot outputs are built on the host and pulled
# back with --pull, so a push never overwrites them with stale copies.
#   bash run/sync_server.sh <ssh host> [--pull]
# The repo goes to ~/$GB_REMOTE_DIR on the host (default: glassbox-cua).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOST="${1:?usage: sync_server.sh <ssh host> [--pull]}"
DIR="${GB_REMOTE_DIR:-glassbox-cua}"
if [ "${2:-}" = "--pull" ]; then
  for d in "$ROOT"/apps/*/; do
    app="$(basename "$d")"
    [ -f "$d/build_snapshot.sh" ] || continue
    rsync -az "$HOST:$DIR/apps/$app/snapshot/" "$d/snapshot/"
  done
  exit 0
fi
rsync -az --exclude runs --exclude .venv --exclude __pycache__ \
  --exclude 'apps/*/snapshot/' "$ROOT/" "$HOST:$DIR/"
