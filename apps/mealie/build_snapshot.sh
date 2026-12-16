#!/usr/bin/env bash
# Build the Mealie snapshot: source at SWEeper's reference (fixed) commit plus a seeded
# PostgreSQL datadir and Mealie DATA_DIR (so SWEeper-Bench's own bug for this app is absent).
# Writes $GB_DATA/snapshots/mealie/{src,db/{pg,data},deps,manifest.json} and, in git,
# apps/mealie/snapshot/{base.sql.gz,manifest.json}.
#
# deps/ is built once (network needed only here) and reused while the lockfiles match:
#   node_modules/   `yarn install --frozen-lockfile` of frontend/ (the SWEeper image deletes its own)
#   pylib/          psycopg2-binary at poetry.lock's version (the image's venv has no PG driver)
#   frontend-dist/  `nuxt generate` of the snapshot's frontend/, + frontend.sha256 (its input hash)
# Usage: DEPS_ONLY=1 bash build_snapshot.sh   (deps only, no compose stack), then:
#        bash build_snapshot.sh
#
# Versioned bases (apps/lib/build_version.sh, one pinned version per task) set GB_COMMIT, GB_IMAGE,
# GB_SNAP_NAME, GB_PATCH. A versioned base gets its own deps dir inside the snapshot
# ($SNAP/appdeps; its path is written to the snapshot's `deps` file, which apps/lib/episode.sh
# exports as APP_DEPS).
# With an official Mealie release image (ghcr.io/mealie-recipes/mealie:vX) the deps differ:
#   node/           the Node runtime of the version's own frontend builder stage
#                   (docker/Dockerfile `FROM node:...`); official images have no Node
#   node_modules/   installed in that Node image (yarn for Nuxt 2, pnpm for Nuxt 3)
#   pylib/          empty (official images ship psycopg2)
#   frontend-dist/  the image's own prebuilt SPA (same commit), so pristine episodes need no build
# Without GB_* the default base is built.
# FE_CACHE_PATCH=<diff> bash build_snapshot.sh  (with GB_* as for the base): only prebuild
#   the frontend of src + that diff into $DEPS/fe-cache/<hash>/ (start.sh serves a cached
#   build whose input hash matches, e.g. a task's reference fix, instead of rebuilding).
set -euo pipefail

REPO=https://github.com/mealie-recipes/mealie.git
DEFAULT_COMMIT=416d7525fc73a3e8342045ad671ce765b95d930f   # sweeper-110 reference_commit
DEFAULT_IMAGE=ghcr.io/evigbyen/sweeper-110:alpha
COMMIT="${GB_COMMIT:-$DEFAULT_COMMIT}"
IMAGE="${GB_IMAGE:-$DEFAULT_IMAGE}"
SNAP_NAME="${GB_SNAP_NAME:-mealie}"
DB_IMAGE=postgres:16.15-alpine
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export GB_DATA="${GB_DATA:-/srv/glassbox}"
SNAP="$GB_DATA/snapshots/$SNAP_NAME"
DEPS="$SNAP/deps"
# A versioned base keeps its deps beside its src/db; the snapshot's `deps` file names them.
if [ "$SNAP_NAME" != mealie ]; then DEPS="$SNAP/appdeps"; fi
CLONE="$GB_DATA/repos/mealie"
tag="$(echo "$SNAP_NAME" | tr -c 'a-z0-9\n' '-')"
if [ "$SNAP_NAME" = mealie ]; then tag=""; fi
export COMPOSE_PROJECT_NAME="gb-pipe-mealie-snapshot-build${tag:+-$tag}"
export EPISODE_DIR="$GB_DATA/episodes/mealie/snapshot-build${tag:+-$tag}"
export APP_IMAGE="$IMAGE" APP_DEPS="$DEPS"
compose() { docker compose -f "$HERE/compose.yml" "$@"; }
OFFICIAL=""; case "$IMAGE" in ghcr.io/mealie-recipes/mealie:*|hkotel/mealie:*) OFFICIAL=1 ;; esac
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker pull -q "$IMAGE" >/dev/null
t_start=$SECONDS

if [ -n "${FE_CACHE_PATCH:-}" ]; then
  # Prebuild one patched frontend into the deps cache (no compose stack).
  [ -d "$SNAP/src" ] || { echo "no snapshot at $SNAP" >&2; exit 1; }
  work="$(mktemp -d)"; sudo cp -a "$SNAP/src" "$work/src"
  sudo patch -p1 --forward --no-backup-if-mismatch -d "$work/src" < "$FE_CACHE_PATCH" >/dev/null
  h="$(docker run --rm --entrypoint bash -v "$work/src:/workspace/product:ro" \
    -v "$HERE/start.sh:/opt/glassbox/start.sh:ro" "$IMAGE" /opt/glassbox/start.sh fe-hash)"
  if [ -f "$DEPS/fe-cache/$h/index.html" ]; then echo "fe-cache: $h already built"; sudo rm -rf "$work"; exit 0; fi
  sudo mkdir -p "$DEPS/fe-cache"; sudo chmod 777 "$DEPS/fe-cache"
  docker run --rm --network none --entrypoint bash -v "$work/src:/workspace/product:ro" \
    -v "$DEPS:/opt/glassbox-deps:ro" -v "$DEPS/fe-cache:/fe-cache" -v "$HERE/start.sh:/opt/glassbox/start.sh:ro" \
    "$IMAGE" -c "bash /opt/glassbox/start.sh build-into /fe-cache/$h >/tmp/b.log 2>&1 || { tail -60 /tmp/b.log; exit 1; }"
  sudo rm -rf "$work"
  echo "fe-cache: built $h in $((SECONDS - t_start)) s"
  exit 0
fi

# 1. Source tree at the pinned commit
[ -d "$CLONE/.git" ] || git clone -q "$REPO" "$CLONE"
sudo git -C "$CLONE" cat-file -e "$COMMIT^{commit}" 2>/dev/null || sudo git -C "$CLONE" fetch -q origin "$COMMIT"
COMMIT="$(sudo git -C "$CLONE" rev-parse "$COMMIT^{commit}")"
compose down --volumes >/dev/null 2>&1 || true
sudo rm -rf "$SNAP/src" "$SNAP/db" "$SNAP/manifest.json" "$EPISODE_DIR"
mkdir -p "$SNAP/src" "$DEPS" "$EPISODE_DIR/db/pg" "$EPISODE_DIR/db/data"
sudo git -C "$CLONE" archive "$COMMIT" | tar -C "$SNAP/src" -xf -
if [ -n "${GB_PATCH:-}" ]; then sudo patch -p1 --forward -d "$SNAP/src" < "$GB_PATCH"; fi
cp -a "$SNAP/src" "$EPISODE_DIR/src"

# 2. Dependencies (skipped when the lockfiles haven't changed)
locks=""
for f in frontend/yarn.lock frontend/pnpm-lock.yaml poetry.lock uv.lock; do
  [ -f "$SNAP/src/$f" ] && locks="$locks $SNAP/src/$f"
done
stamp="$(cat $locks | sha256sum | cut -c1-64)"
if [ -n "$OFFICIAL" ]; then stamp="$(echo "$stamp $IMAGE" | sha256sum | cut -c1-64)"; fi
if [ "$(cat "$DEPS/stamp" 2>/dev/null)" != "$stamp" ]; then
  echo "deps: installing node_modules and psycopg2 (network)"
  sudo rm -rf "$DEPS"; mkdir -p "$DEPS"
  if [ -z "$OFFICIAL" ]; then
    psycopg="$(grep -A1 '^name = "psycopg2-binary"' "$SNAP/src/poetry.lock" | sed -n 's/^version = "\(.*\)"/\1/p')"
    docker run --rm --entrypoint bash -v "$SNAP/src/frontend:/fe:ro" -v "$DEPS:/out" "$IMAGE" -c "
      set -e
      cp -a /fe /tmp/fe && cd /tmp/fe && rm -rf node_modules
      yarn install --frozen-lockfile --non-interactive --network-timeout 1000000 >/tmp/yarn.log 2>&1 || { tail -40 /tmp/yarn.log; exit 1; }
      mv /tmp/fe/node_modules /out/node_modules
      pip install -q --no-deps --target /out/pylib psycopg2-binary==$psycopg"
  else
    # The version's own frontend builder image (first `FROM node:` in docker/Dockerfile).
    node_image="$(sed -n 's/^FROM \(node:[^ ]*\).*/\1/p' "$SNAP/src/docker/Dockerfile" | head -n1)"
    [ -n "$node_image" ] || { echo "no node builder image in docker/Dockerfile" >&2; exit 1; }
    echo "deps: node builder $node_image"
    if [ -f "$SNAP/src/frontend/pnpm-lock.yaml" ]; then
      pnpm_ver="$(sed -n 's/.*npm install --global \(pnpm@[^ ]*\).*/\1/p' "$SNAP/src/docker/Dockerfile" | head -n1)"
      install="npm install --global ${pnpm_ver:-pnpm} >/dev/null 2>&1 && CI=true pnpm install --frozen-lockfile --config.node-linker=hoisted"
    else
      install="yarn install --frozen-lockfile --non-interactive --production=false --network-timeout 1000000"
    fi
    docker run --rm --entrypoint bash -v "$SNAP/src/frontend:/fe:ro" -v "$DEPS:/out" "$node_image" -c "
      set -e
      cp -a /fe /tmp/fe && cd /tmp/fe && rm -rf node_modules
      $install >/tmp/install.log 2>&1 || { tail -40 /tmp/install.log; exit 1; }
      mv /tmp/fe/node_modules /out/node_modules
      mkdir -p /out/node/bin /out/pylib && cp \$(command -v node) /out/node/bin/node
      chown -R $(id -u):$(id -g) /out"
    # The image's prebuilt SPA of this same commit (Nuxt 2: /spa/static; Nuxt 3: in the wheel).
    docker run --rm --entrypoint bash -v "$DEPS:/out" "$IMAGE" -c '
      set -e
      d=/spa/static
      [ -f "$d/index.html" ] || d="$(python -c "import mealie,os;print(os.path.join(os.path.dirname(mealie.__file__),\"frontend\"))")"
      cp -a "$d" /out/frontend-dist; chown -R '"$(id -u):$(id -g)"' /out/frontend-dist'
  fi
  echo "$stamp" | sudo tee "$DEPS/stamp" >/dev/null
fi

# 2b. Pristine frontend build (offline, exactly as restart.sh would build it)
fe_hash="$(docker run --rm --entrypoint bash -v "$SNAP/src:/workspace/product:ro" \
  -v "$HERE/start.sh:/opt/glassbox/start.sh:ro" "$IMAGE" /opt/glassbox/start.sh fe-hash)"
if [ -n "$OFFICIAL" ]; then
  # Official image: frontend-dist is the image's own build of this frontend/.
  echo "$fe_hash" | sudo tee "$DEPS/frontend.sha256" >/dev/null
elif [ "$(cat "$DEPS/frontend.sha256" 2>/dev/null)" != "$fe_hash" ]; then
  echo "deps: nuxt generate (pristine frontend)"
  t0=$SECONDS
  docker run --rm --network none --entrypoint bash -v "$SNAP/src:/workspace/product:ro" \
    -v "$DEPS:/opt/glassbox-deps" -v "$HERE/start.sh:/opt/glassbox/start.sh:ro" \
    "$IMAGE" -c 'bash /opt/glassbox/start.sh build-into /opt/glassbox-deps/frontend-dist >/tmp/b.log 2>&1 || { tail -60 /tmp/b.log; exit 1; }'
  echo "$fe_hash" | sudo tee "$DEPS/frontend.sha256" >/dev/null
  echo "deps: nuxt generate took $((SECONDS - t0)) s"
fi

# DEPS_ONLY=1: stop here (steps 1-2 start no compose stack).
if [ -n "${DEPS_ONLY:-}" ]; then echo "deps ready at $DEPS"; exit 0; fi

# 3. Fresh DB, migrate, base seed through the API
compose up -d --wait db
if [ "$SNAP_NAME" = mealie ]; then
  compose run --rm --no-deps app seed
else
  # Same base data via seeds/_base_seed.py, which also works on Mealie 3.25+ (token revoked
  # on password change).
  compose run --rm --no-deps -e GB_BASE_SEED=/opt/gbseeds/_base_seed.py \
    -v "$HERE/seeds:/opt/gbseeds:ro" app seed
fi

# 3b. Settle: start once and hit health, so lazy first-request writes happen now.
source "$HERE/app.conf"
source "$HERE/../lib/health.sh"
compose up -d --no-deps app
wait_healthy
compose exec -T app curl -sf -o /dev/null http://127.0.0.1:9000/login
compose exec -T app curl -sf -o /dev/null http://127.0.0.1:9000/api/app/about/startup-info
compose stop --timeout 5 app

# 4. Logical dump for git, then a clean shutdown and a physical copy for fast resets
OUTDIR="$HERE/snapshot"
# Versioned bases: the dump and manifest stay in the snapshot dir (build_version.sh records
# them in snapshot/versions/).
if [ "$SNAP_NAME" != mealie ]; then OUTDIR="$SNAP"; sudo chown "$(id -u)" "$SNAP"; fi
mkdir -p "$OUTDIR"
compose exec -T db $DB_DUMP | gzip -n > "$OUTDIR/base.sql.gz"
compose stop --timeout 30 db
sudo cp -a "$EPISODE_DIR/db" "$SNAP/db"
compose down --volumes >/dev/null
sudo rm -rf "$EPISODE_DIR"

src_hash="$(cd "$SNAP/src" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)"
cat > "$OUTDIR/manifest.json.new" <<EOF
{
  "app": "mealie",
  "case_id": "sweeper-110",
  "snapshot": "$SNAP_NAME",
  "repo": "$REPO",
  "commit": "$COMMIT",
  "image": "$IMAGE",
  "image_digest": "$(docker image inspect --format '{{index .RepoDigests 0}}' "$IMAGE")",
  "db_image": "$(docker image inspect --format '{{index .RepoDigests 0}}' "$DB_IMAGE")",
  "src_sha256": "$src_hash",
  "deps_stamp": "$stamp",
  "frontend_sha256": "$fe_hash",
  "dump_sha256": "$(sha256sum "$OUTDIR/base.sql.gz" | cut -c1-64)",
  "patch": "${GB_PATCH:+applied}"
}
EOF
mv "$OUTDIR/manifest.json.new" "$OUTDIR/manifest.json"
[ "$OUTDIR" = "$SNAP" ] || cp "$OUTDIR/manifest.json" "$SNAP/manifest.json"
if [ "$SNAP_NAME" != mealie ]; then echo "$DEPS" | sudo tee "$SNAP/deps" >/dev/null; fi
echo "snapshot ready at $SNAP ($((SECONDS - t_start)) s)"
