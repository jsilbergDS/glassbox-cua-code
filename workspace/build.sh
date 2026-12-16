#!/usr/bin/env bash
# Build the agent workspace images (browser, shells, scripted solver). Run on the Docker host.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
docker build -q -t glassbox/browser:dev "$HERE/browser"
docker build -q -t glassbox/shell:dev "$HERE/shell"
docker build -q -t glassbox/solver:dev "$HERE/solver"
