#!/usr/bin/env bash
# Lesion-measurement snapshots (case_studies/qupath/job.py):
#   OUTLINES=<outlines.json> [WITH_SRC=1] apps/qupath/build_measure_snapshot.sh <name> <slide> [<slide>...]
# Makes $GB_DATA/snapshots/qupath@<name>/ with
#   state/project/  a QuPath project holding the given slides (image type H&E, make_project.groovy),
#                   each with its expert metastasis outlines already present as locked Tumor
#                   annotations (import_outlines.groovy, from OUTLINES, written by job.py)
#   deps            names a directory holding only these slides, mounted read-only at /slides
#   db/             empty placeholder
# With WITH_SRC=1 (practice, gui_rw): src/ is the QuPath source at the release tag (QP_TAG_EXPECT,
# default v0.7.0) owned by the agent user, state/build/ Gradle's compiled build tree with the hashes
# of its module jars (build-qupath.sh --baseline, so the first restart_app is incremental), and
# state/appjars/ empty.
# Without it (exams, gui), src/ is an empty placeholder and state/appjars/ is empty (release jars).
# The XML files and labels never go into the snapshot; only the polygons do (they are the task).
set -euo pipefail
NAME="${1:?snapshot name}"; shift
[ $# -ge 1 ] || { echo "no slides" >&2; exit 2; }
: "${OUTLINES:?OUTLINES=outlines.json}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GB_DATA="${GB_DATA:-/srv/glassbox}"
SLIDES="${SLIDES:?SLIDES=<directory of CAMELYON17 .tif slides>}"
QUPATH_SRC="${QUPATH_SRC:?QUPATH_SRC=<a QuPath git checkout>}"
IMAGE="${QUPATH_IMAGE:-pathfeas/qupath:0.7.0}"
SD="$GB_DATA/snapshots/qupath-slides/$NAME"
SNAP="$GB_DATA/snapshots/qupath@$NAME"
sudo rm -rf "$SD" "$SNAP"
mkdir -p "$SD" "$SNAP/db" "$SNAP/state/project" "$SNAP/state/build" "$SNAP/state/appjars"
for S in "$@"; do
  [ -s "$SLIDES/$S.tif" ] || { echo "no slide $SLIDES/$S.tif" >&2; exit 1; }
  ln "$SLIDES/$S.tif" "$SD/$S.tif" 2>/dev/null || cp "$SLIDES/$S.tif" "$SD/$S.tif"
done
WORK="$(mktemp -d)"
cp "$OUTLINES" "$WORK/outlines.json"
chmod -R a+rX "$WORK"
docker run --rm --network none --cpus 4 --memory 6g -u 1000:1000 \
  -e DISPLAY= -e JAVA_TOOL_OPTIONS=-Djava.awt.headless=true \
  -v "$SD:/slides:ro" -v "$SNAP/state/project:/project" -v "$HERE/make_project.groovy:/work/make_project.groovy:ro" \
  --entrypoint /opt/qupath/bin/QuPath "$IMAGE" script /work/make_project.groovy 2>&1 | grep -E "project ok|ERROR|Exception" || true
[ -f "$SNAP/state/project/project.qpproj" ] || { echo "project not written" >&2; exit 1; }
docker run --rm --network none --cpus 4 --memory 6g -u 1000:1000 \
  -e DISPLAY= -e JAVA_TOOL_OPTIONS=-Djava.awt.headless=true \
  -v "$SD:/slides:ro" -v "$SNAP/state/project:/project" -v "$WORK:/work:ro" \
  -v "$HERE/import_outlines.groovy:/scripts/import_outlines.groovy:ro" \
  --entrypoint /opt/qupath/bin/QuPath "$IMAGE" script -p /project/project.qpproj /scripts/import_outlines.groovy 2>&1 \
  | grep -E "imported|ERROR|Exception|Assertion" || true
rm -rf "$WORK"
n_ok=$(ls "$SNAP"/state/project/data/*/data.qpdata 2>/dev/null | wc -l)
[ "$n_ok" -eq $# ] || { echo "only $n_ok of $# images have data" >&2; exit 1; }
if [ "${WITH_SRC:-0}" = 1 ]; then
  TAG_EXPECT="${QP_TAG_EXPECT:-v0.7.0}"
  [ "$(git -c safe.directory="*" -C "$QUPATH_SRC" describe --tags)" = "$TAG_EXPECT" ] || { echo "$QUPATH_SRC is not at $TAG_EXPECT" >&2; exit 1; }
  git -c safe.directory="*" clone -q "$QUPATH_SRC" "$SNAP/src"
  git -C "$SNAP/src" remote remove origin
  t0=$(date +%s)
  docker run --rm --network none --cpus 4 --memory 6g -v "$SNAP/src:/src:ro" -v "$SNAP/state/build:/build" \
    -v "$SNAP/state/appjars:/appjars" -v "$HERE/build-qupath.sh:/usr/local/bin/build-qupath.sh:ro" \
    --entrypoint /usr/local/bin/build-qupath.sh "${QP_BUILDER_IMAGE:-pathfeas/qpbuild07:cache}" --baseline
  echo "baseline build: $(( $(date +%s) - t0 )) s"
  sudo chown -R 1000:1000 "$SNAP/src"
else
  mkdir -p "$SNAP/src"
fi
echo "$SD" > "$SNAP/deps"
# The app image and build image this snapshot was made with (apps/lib/episode.sh exports them for compose).
echo "$IMAGE" > "$SNAP/image"
echo "${QP_BUILDER_IMAGE:-pathfeas/qpbuild07:cache}" > "$SNAP/builder"
cat > "$SNAP/manifest.json" <<JSON
{"app": "qupath", "slides": "$*", "image": "$IMAGE", "with_src": "${WITH_SRC:-0}",
 "outlines": "CAMELYON17 XML, Tumor group, locked annotations", "built": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
 "slide_md5_from": "CAMELYON17 checksums.md5"}
JSON
echo "snapshot $SNAP"
