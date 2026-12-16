# QuPath

QuPath is a desktop app for viewing and annotating whole-slide pathology images. The study pins the QuPath 0.7.0
release (Linux build in `Dockerfile`; source at tag `v0.7.0` for the glass box agent, rebuilt by `build-qupath.sh`).
It runs in the agent's display container instead of a browser (`workspace.browser.yml`, `workspace.shell.yml`).
Used by the QuPath case study in `case_studies/qupath/` (snapshots: `build_measure_snapshot.sh`).
