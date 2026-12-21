"""OHIF case study: the half-pixel checks behind case_studies/README.md (made after the exams; not exam scores).

    uv run --group analysis python case_studies/ohif/half_pixel_check.py RUN_RECORDS [BUILD_RUN]

BUILD_RUN is the build's run folder under RUN_RECORDS/ohif-server/runs: rad-oa313-rec3 (Auto Contour, the default) or
rad-oa313-rec10_cs (Click to Outline, the build in the post).

1. Where each arm's saved outlines sit relative to the reference nodule (median offset of the outline's center from
   the center of the reference pixels, in DICOM image coordinates where pixel x spans [x, x+1]), and the fractional
   parts of the build's contour vertices.
2. The build's IoU if its 23 Auto Contour polylines are moved back by (+0.5, +0.5) px, undoing the extra -0.5 in
   AutoContourROITool.ts (autocontour.diff line 334); its one hand-drawn circle is left as saved.

Expected output, rad-oa313-rec3: original ELLIPSE median offset about (+0.02, -0.02); build POLYLINE vertices all end
in .5; moved-back build mean IoU 0.790, higher than the original on 19 of 24 nodules.
rad-oa313-rec10_cs: build POLYLINE median offset about (+0.13, +0.06), no half-pixel shift; moving its contours by
(+0.5, +0.5) lowers mean IoU from 0.777 to 0.668.
"""
import json
import sys
from pathlib import Path

import numpy as np
from shapely.affinity import translate

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from case_studies.ohif.counts import ARMS as COUNT_ARMS  # noqa: E402
from case_studies.ohif.score import collect_geoms, ref_geom, score_batch, sr_outlines  # noqa: E402


def main() -> None:
    rec = Path(sys.argv[1])
    build = sys.argv[2] if len(sys.argv) > 2 else "rad-oa313-rec3"
    ARMS = {"original": COUNT_ARMS["original"], "build": (build, ["1dn", "2dn", "3dn"])}
    truth = json.loads((rec / "ohif-server/truth/radfeas/oracle_annot_truth.json").read_text())
    per = {}
    for arm, (run, keys) in ARMS.items():
        exams = json.loads((rec / "ohif-server/runs" / run / "job.json").read_text())["exams"]
        offs, fracs = {}, []
        for k in keys:
            saved = rec / "ohif-server/runs" / run / f"score-exam-{k}" / "saved"
            for sr in sorted(saved.glob("SR-*.dcm")):
                for kind, pts, uid in sr_outlines(sr):
                    p = next((p for p in exams[k]["patients"] if uid in truth[p]["viewer_slice_of_sop"]), None)
                    if p is None:
                        continue
                    sl = truth[p]["viewer_slice_of_sop"][uid]
                    P = np.array(pts, float)
                    c = P[:4].mean(0) if kind == "ELLIPSE" else P[0] if kind == "CIRCLE" else P.mean(0)
                    if kind == "POLYLINE":
                        fracs += list(np.round(P % 1, 3).ravel())
                    d = min((c - np.array(ref_geom(n).centroid.coords[0]) for n in truth[p]["nodules"]
                             if n["viewer_slice"] == sl), key=np.linalg.norm, default=None)
                    if d is not None:
                        offs.setdefault(kind, []).append(d)
            if arm == "build":
                g = [(f, kd, translate(gm, 0.5, 0.5) if kd == "POLYLINE" else gm, u)
                     for f, kd, gm, u in collect_geoms(saved)]
                res = score_batch(saved, truth, exams[k]["patients"], geoms_override=g)
                for pid, v in res["patients"].items():
                    for n in v["per_nodule"]:
                        per[(pid, n["nodule"])] = n["iou"]
        for kind, a in offs.items():
            print(f"{arm} {kind}: {len(a)} outlines, median center offset (x, y) {np.round(np.median(a, 0), 3)} px")
        if fracs:
            u, c = np.unique(fracs, return_counts=True)
            print(f"{arm} POLYLINE vertex coordinates, fractional parts: {dict(zip(u.tolist(), c.tolist()))}")
    orig = {}
    for e in json.loads((ROOT / "case_studies/ohif/data/exams.json").read_text())["original"]["exams"].values():
        for pid, v in e["per_patient"].items():
            for n in v["per_nodule"]:
                orig[(pid, n["nodule"])] = n["iou"]
    v = list(per.values())
    print(f"build with contours moved back by half a pixel: mean IoU {np.mean(v):.3f}, IoU >= 0.50 on "
          f"{sum(x >= 0.5 for x in v)}, >= 0.70 on {sum(x >= 0.7 for x in v)}; higher than the original on "
          f"{sum(per[k] > orig[k] for k in orig)} of {len(orig)} nodules")


if __name__ == "__main__":
    main()
