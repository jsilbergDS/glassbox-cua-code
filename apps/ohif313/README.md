# OHIF Viewer

OHIF Viewer is a web viewer for medical images (DICOM), here backed by an Orthanc image server. The study pins
OHIF Viewer 3.13.18; the folder name `ohif313` is the app id that the runs, snapshots and Docker names use.
`start.sh` builds the (possibly edited) viewer source, and `workspace.browser.yml` gives the agent's browser the
software WebGL the viewer needs. Used by the OHIF case study in `case_studies/ohif/`.
