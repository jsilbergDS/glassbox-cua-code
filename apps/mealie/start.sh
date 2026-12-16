#!/usr/bin/env bash
# Entrypoint for the Mealie app container, in place of SWEeper-Bench's product-yarn (which uses
# SQLite in /tmp and wiped it on every start). Here the DB is the separate `db` service
# (PostgreSQL) and starting never drops or reseeds it, so restart keeps the agent's progress.
#   serve        : make sure the frontend build matches frontend/, then run uvicorn on :9000
#                  (FastAPI serves the API and the generated Nuxt SPA on the same port)
#   build        : only the frontend step of serve (restart.sh runs it before restarting,
#                  so a failed build is reported with its error text)
#   build-into D : nuxt generate frontend/ into D (build_snapshot.sh: the pristine build)
#   fe-hash      : print the frontend/ hash that decides whether a build is needed
#   seed         : migrate the empty DB, then load the base seed (seed.py) through the API
#   taskseed F   : run a task seed (apps/mealie/seeds/<task>.py) against a local uvicorn on the
#                  already seeded DB (apps/lib/build_task_snapshot.sh); never re-migrates or reseeds
# Versioned bases on official release images (apps/mealie/build_snapshot.sh) bring their own
# Node runtime in $DEPS/node (official images have none) and may have a Nuxt 3 frontend
# (frontend/nuxt.config.ts), which builds to .output/public instead of dist/. A build whose
# input hash has a prebuilt copy in $DEPS/fe-cache/<hash>/ is served from there.
# DB settings come from the environment (compose.yml); nothing is written into the source.
set -euo pipefail

SRC=/workspace/product
DEPS=/opt/glassbox-deps          # snapshot deps, read-only: node_modules, pylib, frontend-dist
FE=/var/lib/glassbox-fe          # per-episode frontend build ($EPISODE_DIR/fe)
PORT=9000

export PYTHONPATH="$SRC:$DEPS/pylib"    # pylib: psycopg2-binary (not in the image)
export PRODUCTION=true TESTING=false API_PORT="$PORT" HOST=0.0.0.0
export ALLOW_SIGNUP=true API_DOCS=false
export NUXT_TELEMETRY_DISABLED=1 NODE_OPTIONS=--max-old-space-size=4096
if [ -x "$DEPS/node/bin/node" ]; then export PATH="$DEPS/node/bin:$PATH"; fi

# Older official images (v1.x) have no curl, which apps/lib/health.sh and build_snapshot.sh
# run in this container (`compose exec app curl ...`). Install a minimal stand-in (the
# flags those use: -s -f -o FILE -w '%{http_code}' --max-time N) in the container's own
# filesystem; the source tree is untouched.
if ! command -v curl >/dev/null 2>&1 && [ -w /usr/local/bin ]; then
  cat > /usr/local/bin/curl <<'PYCURL'
#!/usr/bin/env python3
import sys, urllib.request, urllib.error
args = sys.argv[1:]; out = None; fmt = None; fail = False; timeout = 30; url = None
i = 0
while i < len(args):
    a = args[i]
    if a in ("-o", "--output"): out = args[i + 1]; i += 1
    elif a in ("-w", "--write-out"): fmt = args[i + 1]; i += 1
    elif a in ("-m", "--max-time"): timeout = float(args[i + 1]); i += 1
    elif a.startswith("-") and not a.startswith("--"): fail = fail or "f" in a
    elif a == "--fail": fail = True
    elif not a.startswith("-"): url = a
    i += 1
code, body = 0, b""
try:
    with urllib.request.urlopen(url, timeout=timeout) as r: code, body = r.status, r.read()
except urllib.error.HTTPError as e: code, body = e.code, e.read()
except Exception: code = 0
if not (fail and code >= 400):
    if out and out != "/dev/null": open(out, "wb").write(body)
    elif not out: sys.stdout.buffer.write(body)
if fmt: sys.stdout.write(fmt.replace("\\n", "\n").replace("%{http_code}", "%03d" % code))
sys.exit(7 if code == 0 else (22 if fail and code >= 400 else 0))
PYCURL
  chmod 755 /usr/local/bin/curl
fi

fe_hash() {
  (cd "$SRC/frontend" && find . -type f ! -path './node_modules/*' ! -path './.nuxt/*' \
    ! -path './dist/*' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)
}

# build_into <outdir>: copy frontend/ to a work dir, link the prebuilt node_modules, generate.
build_into() {
  local out="$1" work="$FE/work"
  mkdir -p "$FE"
  rm -rf "$work"; mkdir -p "$work"
  tar -C "$SRC/frontend" --exclude=./node_modules --exclude=./.nuxt --exclude=./dist -cf - . \
    | tar -C "$work" -xf -
  ln -s "$DEPS/node_modules" "$work/node_modules"
  if [ -f "$work/nuxt.config.ts" ]; then
    # Nuxt 3: buildDir .nuxt and .output stay inside the work copy. It also writes
    # node_modules/.cache, so node_modules is a writable dir of links into the read-only
    # (hoisted) deps rather than one link.
    rm "$work/node_modules"; mkdir "$work/node_modules"
    for e in "$DEPS"/node_modules/* "$DEPS"/node_modules/.bin "$DEPS"/node_modules/.modules.yaml; do
      [ -e "$e" ] && ln -s "$e" "$work/node_modules/$(basename "$e")"
    done
    (cd "$work" && node_modules/.bin/nuxt generate 2>&1) || return 1
    [ -f "$work/.output/public/index.html" ] || { echo "nuxt generate produced no .output/public/index.html" >&2; return 1; }
    rm -rf "$out.new"; cp -a "$work/.output/public" "$out.new"
    rm -rf "$out"; mv "$out.new" "$out"
    return 0
  fi
  # `nuxt generate` puts its buildDir in node_modules/.cache/nuxt (static.cacheDir unset),
  # which is read-only here and, through the symlink, outside the project. Use $FE instead.
  cat > "$work/glassbox.nuxt.config.js" <<EOF
import config from "./nuxt.config.js";
export default { ...config, static: { ...(config.static || {}), cacheDir: "$FE/nuxt-build" } };
EOF
  (cd "$work" && node_modules/.bin/nuxt generate --spa --config-file glassbox.nuxt.config.js 2>&1) \
    || return 1
  [ -f "$work/dist/index.html" ] || { echo "nuxt generate produced no dist/index.html" >&2; return 1; }
  rm -rf "$out.new"; mv "$work/dist" "$out.new"
  rm -rf "$out"; mv "$out.new" "$out"
}

# Sets STATIC_FILES: the pristine build if frontend/ is unchanged, else this episode's build
# (rebuilt only when frontend/ changed since the last build).
ensure_frontend() {
  local h; h="$(fe_hash)"
  if [ "$h" = "$(cat "$DEPS/frontend.sha256")" ]; then
    export STATIC_FILES="$DEPS/frontend-dist"; return 0
  fi
  if [ -f "$DEPS/fe-cache/$h/index.html" ]; then
    export STATIC_FILES="$DEPS/fe-cache/$h"; return 0
  fi
  if [ "$(cat "$FE/dist.sha256" 2>/dev/null)" != "$h" ]; then
    echo "frontend/ changed: running nuxt generate" >&2
    rm -f "$FE/dist.sha256"
    build_into "$FE/dist" >&2 || { echo "FRONTEND BUILD FAILED" >&2; return 1; }
    echo "$h" > "$FE/dist.sha256"
  fi
  export STATIC_FILES="$FE/dist"
}

case "${1:-serve}" in
  serve)
    ensure_frontend
    cd "$SRC"
    exec uvicorn mealie.app:app --host 0.0.0.0 --port "$PORT" --forwarded-allow-ips='*'
    ;;
  build)
    ensure_frontend
    ;;
  build-into)
    build_into "${2:?outdir}"
    ;;
  fe-hash)
    fe_hash
    ;;
  seed)
    export STATIC_FILES="$DEPS/frontend-dist"
    cd "$SRC"
    python mealie/db/init_db.py
    uvicorn mealie.app:app --host 127.0.0.1 --port "$PORT" > /tmp/seed-uvicorn.log 2>&1 &
    pid=$!
    # GB_BASE_SEED: versioned bases use apps/mealie/seeds/_base_seed.py (same data).
    python "${GB_BASE_SEED:-/opt/glassbox/seed.py}" "http://127.0.0.1:$PORT" || { cat /tmp/seed-uvicorn.log; exit 1; }
    kill "$pid"; wait "$pid" || true
    ;;
  taskseed)
    file="${2:?seed file}"
    export STATIC_FILES="$DEPS/frontend-dist"
    cd "$SRC"
    uvicorn mealie.app:app --host 127.0.0.1 --port "$PORT" > /tmp/seed-uvicorn.log 2>&1 &
    pid=$!
    python "$file" "http://127.0.0.1:$PORT" || { cat /tmp/seed-uvicorn.log; exit 1; }
    kill "$pid"; wait "$pid" || true
    ;;
  *)
    echo "usage: start.sh serve|build|build-into <dir>|fe-hash|seed|taskseed <file>" >&2; exit 2 ;;
esac
