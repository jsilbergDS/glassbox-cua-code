#!/usr/bin/env bash
# App entrypoint for OHIF episodes: build the (possibly edited) viewer source into
# /workspace/build/dist, unless the served build is already of this source (no source file newer
# than the marker /workspace/build/built, which restart.sh deletes), then serve it with nginx.
set -euo pipefail
cd /workspace/product
B=/workspace/build
stale="$(find . \( -name node_modules -o -path ./platform/app/dist \) -prune -o -type f -newer "$B/built" -print -quit 2>/dev/null || echo nomarker)"
if [ -f "$B/built" ] && [ -f "$B/dist/index.html" ] && [ -z "$stale" ]; then
  echo "build: skipped (served build is of this source)" >&2
else
  t0=$SECONDS
  rm -f "$B/built"
  rm -rf platform/app/dist
  if ! (cd platform/app && NODE_ENV=production QUICK_BUILD=true FORCE_COLOR=0 NODE_OPTIONS=--max-old-space-size=6144 \
        nice -n 10 ../../node_modules/.bin/rspack build --config .webpack/webpack.pwa.js \
        >"$B/build.log" 2>&1); then
    if grep -q 'ERROR\|×' "$B/build.log"; then
      grep -A 15 -E 'ERROR|×' "$B/build.log" | head -80 >&2
    else
      grep -v '^\s*$' "$B/build.log" | tail -60 >&2
    fi
    rm -rf platform/app/dist
    echo "build failed" >&2
    exit 1
  fi
  rm -rf "$B/dist"
  mv platform/app/dist "$B/dist"
  touch "$B/built"
  echo "build: $((SECONDS - t0)) s" >&2
fi
[ "${BUILD_ONLY:-}" = 1 ] && exit 0
exec nginx -g 'daemon off;'
