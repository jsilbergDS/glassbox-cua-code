#!/usr/bin/env bash
# Inside the builder container (apps/qupath/workspace.shell.yml), for restart_app: copy the agent's
# source (/src) over the build tree (/build/qupath; Gradle's outputs stay there, not in /src),
# compile every module offline, and put the jar of each module whose source differs from the release
# tag into /appjars, which the display container overlays on the release jars at start
# (apps/qupath/start-qupath.sh). QuPath stamps a build time into every jar, so jar hashes can't
# tell changed modules apart; the source diff does. A change to the build itself (buildSrc, Gradle
# files) puts every module jar in; other files outside the modules (notes, loose scripts) none.
# `--baseline` records the module jars' hashes (snapshot builders).
set -uo pipefail
mkdir -p /build/qupath
tar -C /src --exclude=./.git -cf - . | tar -C /build/qupath -xf -
cd /build/qupath
s=$(date +%s)
if ! ./gradlew --offline -q jar > /build/gradle.log 2>&1; then
  echo "QuPath build failed:"; grep -v -i "^warning\|deprecat" /build/gradle.log | sed "s#/build/qupath/#/src/#g" | tail -60; exit 1
fi
# The release tag the source was cloned at (v0.5.1 or v0.7.0), and its version for the jar names.
RTAG="$(git -c safe.directory='*' -C /src describe --tags --abbrev=0 2>/dev/null || echo v0.5.1)"
VER="${RTAG#v}"
jars() { ls -1 qupath-*/build/libs/qupath-*-"$VER".jar 2>/dev/null | grep -v -e sources -e javadoc; }
if [ "${1:-}" = --baseline ]; then
  jars | xargs sha256sum > /build/baseline.sha256; echo "baseline: $(wc -l < /build/baseline.sha256) module jars"; exit 0
fi

# Changed paths against the release tag (committed or not, plus new files), as the agent left /src.
TAG="$(git -c safe.directory='*' -C /src rev-list -n1 "$RTAG" 2>/dev/null || echo 4e6bfc31904be7ee39c10d457149cb962002e1f2)"   # the release tag's commit (v0.5.1: 4e6bfc31)
g() { git -c safe.directory='*' -C /src "$@"; }
changed="$( { g diff --name-only "$TAG"; g ls-files --others --exclude-standard; } | sort -u)"
mods="$(echo "$changed" | grep . | cut -d/ -f1 | sort -u)"
all=0
for m in $mods; do
  case "$m" in buildSrc|gradle|build.gradle*|settings.gradle*|gradle.properties|libs.versions.toml) all=1 ;; esac
done
rm -f /appjars/*.jar
n=0
for f in $(jars); do
  m="${f%%/*}"
  if [ $all = 1 ] || echo "$mods" | grep -qx "$m"; then cp "$f" /appjars/; n=$((n+1)); echo "rebuilt: $(basename "$f")"; fi
  grep -q " $f\$" /build/baseline.sha256 || echo "new module jar (not loaded by QuPath): $f"
done
echo "build: $(( $(date +%s)-s )) s, $n changed module jar(s)"
