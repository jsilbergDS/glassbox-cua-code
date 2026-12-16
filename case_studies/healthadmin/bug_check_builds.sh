#!/usr/bin/env bash
# Run a scripted EMR check (no model calls) on the original HealthAdminBench app and on build snapshots:
#     bash case_studies/healthadmin/bug_check_builds.sh healthadmin healthadmin@clinic
# CHECK picks the script (default bug_check.py; also note_replay.py or save_check.py) and OUTNAME its
# result file (default result.json). Results and screenshots go to OUT_DIR/<snapshot>/ (default
# runs/hab-note-checks). Each snapshot's source is served by apps/healthadmin/start.sh, as in an episode.
# Needs the healthadmin and solver images and GB_DATA (default /srv/glassbox) holding the snapshots and the portals'
# node_modules (hab/portals/node_modules).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
GB_DATA=${GB_DATA:-/srv/glassbox}
O=${OUT_DIR:-$ROOT/runs/hab-note-checks}; mkdir -p "$O"
NET=habcheck
docker network create "$NET" >/dev/null 2>&1 || true
for S in "$@"; do
  N=$NET-$(echo "$S" | tr '@' '-')
  docker rm -f "$N" >/dev/null 2>&1 || true
  docker run -d --name "$N" --network "$NET" --network-alias habapp \
    -v "$GB_DATA/snapshots/$S/src":/workspace/product:ro \
    -v "$GB_DATA/hab/portals/node_modules":/srv/app/node_modules:ro \
    -v "$ROOT/apps/healthadmin/start.sh":/opt/glassbox/start.sh:ro \
    --entrypoint sh glassbox/healthadmin:dev /opt/glassbox/start.sh serve >/dev/null
  ok=
  for i in $(seq 90); do
    docker run --rm --network "$NET" glassbox/solver:dev curl -fs -o /dev/null http://habapp:3002/emr/worklist && { ok=1; break; }
    sleep 4
  done
  [ -n "$ok" ] || { echo "$S: app did not come up"; docker logs --tail 30 "$N"; docker rm -f "$N"; exit 1; }
  mkdir -p "$O/$S"
  docker run --rm --network "$NET" -v "$O/$S":/out -v "$ROOT/case_studies/healthadmin":/s:ro glassbox/solver:dev \
    python /s/"${CHECK:-bug_check.py}" http://habapp:3002 /out/"${OUTNAME:-result.json}"
  docker rm -f "$N" >/dev/null
done
docker network rm "$NET" >/dev/null
