#!/usr/bin/env bash
# Build the dev runtime image for one Karakeep commit (Dockerfile.dev next to this file).
#   build_image.sh <deps-commit> [node-major] [pnpm-version]
# Tags glassbox/karakeep:<commit12>. <deps-commit> is the commit whose package.json and
# lockfile are installed (normally the task's pinned commit).
set -euo pipefail
WANT="${1:?usage: build_image.sh <deps-commit> [node-major] [pnpm]}"
NODE="${2:-22}"; PNPM="${3:-9.15.4}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLONE="${GB_DATA:-/srv/glassbox}/repos/karakeep"
COMMIT="$(sudo git -C "$CLONE" rev-parse "$WANT^{commit}")"
TAG="glassbox/karakeep:${COMMIT:0:12}"
CTX="$(mktemp -d)"; trap 'sudo rm -rf "$CTX"' EXIT
mkdir -p "$CTX/src"
sudo git -C "$CLONE" archive "$COMMIT" | tar -C "$CTX/src" -xf -
cp "$HERE/Dockerfile.dev" "$CTX/Dockerfile"
docker build -q --build-arg NODE="$NODE" --build-arg PNPM="$PNPM" \
  --label gb.karakeep.commit="$COMMIT" -t "$TAG" "$CTX"
echo "$TAG ($(docker run --rm --entrypoint cat "$TAG" /opt/product-deps/.gb-install) lockfile)"
