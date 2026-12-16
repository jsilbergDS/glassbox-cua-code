"""Eval-side scorer for ABRA Oracle Annotation (t3_seg_* 50%-consensus masks, IoU >= 0.5) on OHIF v3.13.18.
IoU is exact area overlap between each saved outline and the reference mask's pixel squares.
Reads BOTH DICOM SR closed outlines (ELLIPSE, CIRCLE, POLYGON, POLYLINE) AND DICOM SEG binary masks saved to Orthanc.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pydicom
from shapely import make_valid
from shapely.geometry import Polygon, box
from shapely.ops import unary_union


def sr_outlines(sr_path: Path) -> list[tuple[str, list[tuple[float, float]], str | None]]:
    out = []

    def walk(seq):
        for it in seq:
            if it.get("ValueType") == "SCOORD" and it.GraphicType in ("ELLIPSE", "POLYGON", "POLYLINE", "CIRCLE"):
                pts = list(zip(it.GraphicData[0::2], it.GraphicData[1::2]))
                ref = None
                for child in it.get("ContentSequence", []):
                    if child.get("ValueType") == "IMAGE":
                        ref = child.ReferencedSOPSequence[0].ReferencedSOPInstanceUID
                if ref is None and "ReferencedSOPSequence" in it:
                    ref = it.ReferencedSOPSequence[0].ReferencedSOPInstanceUID
                out.append((it.GraphicType, pts, ref))
            if "ContentSequence" in it:
                walk(it.ContentSequence)

    ds = pydicom.dcmread(sr_path)
    if "ContentSequence" in ds:
        walk(ds.ContentSequence)
    return out


def seg_masks(seg_path: Path) -> list[tuple[str, np.ndarray, str | None]]:
    """Extract (kind, 2D bool mask, referenced SOP UID) from a saved DICOM SEG."""
    out = []
    ds = pydicom.dcmread(seg_path)
    px = ds.pixel_array
    if px.ndim == 2:
        px = px[None]
    pfs = getattr(ds, "PerFrameFunctionalGroupsSequence", [])
    for k, pf in enumerate(pfs):
        if k >= px.shape[0] or not px[k].any():
            continue
        ref = None
        try:
            ref = pf.DerivationImageSequence[0].SourceImageSequence[0].ReferencedSOPInstanceUID
        except (AttributeError, IndexError):
            pass
        out.append(("SEG", px[k] > 0, ref))
    return out


# DICOM / Cornerstone3D image coordinates: pixel (col x, row y) is the unit square [x, x+1] x [y, y+1]
# (Cornerstone3D imageToWorldCoords subtracts 0.5 to reach the pixel center). IoU is exact area overlap.
IMG = box(0, 0, 512, 512)


def outline_geom(kind: str, pts):
    """Closed outline from SR image coordinates, as a Shapely polygon (no half-pixel shift: SR coords are pixel-edge based)."""
    if kind == "ELLIPSE" and len(pts) >= 4:
        (a1, a2, b1, b2) = [np.array(p, float) for p in pts[:4]]
        c = (a1 + a2) / 2
        ra, rb = np.linalg.norm(a2 - a1) / 2, np.linalg.norm(b2 - b1) / 2
        ang = np.arctan2(*(a2 - a1)[::-1])
        t = np.linspace(0, 2 * np.pi, 720, endpoint=False)
        xs = c[0] + ra * np.cos(t) * np.cos(ang) - rb * np.sin(t) * np.sin(ang)
        ys = c[1] + ra * np.cos(t) * np.sin(ang) + rb * np.sin(t) * np.cos(ang)
    elif kind == "CIRCLE" and len(pts) >= 2:
        c, e = np.array(pts[0], float), np.array(pts[1], float)
        r = np.linalg.norm(e - c)
        t = np.linspace(0, 2 * np.pi, 720, endpoint=False)
        xs, ys = c[0] + r * np.cos(t), c[1] + r * np.sin(t)
    else:
        if len(pts) < 3:
            return None
        xs, ys = np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
    g = make_valid(Polygon(zip(xs, ys))).intersection(IMG)
    return g if g.area > 0 else None


def mask_geom(mask: np.ndarray):
    """Union of the unit pixel squares [x, x+1] x [y, y+1] of a boolean mask."""
    rr, cc = np.nonzero(mask)
    return unary_union([box(c, r, c + 1, r + 1) for r, c in zip(rr, cc)]) if len(rr) else None


def ref_geom(nd: dict):
    return unary_union([box(c, r, c + 1, r + 1) for c, r in nd["mask_pixels"]])


def collect_geoms(saved: Path) -> list[tuple[str, str, object, str | None]]:
    """Return [(file_name, kind, shapely geometry, ref_sop_uid), ...] for all saved SR outlines and SEG masks."""
    items = []
    if not saved.exists():
        return items
    for sr in sorted(saved.glob("SR-*.dcm")):
        try:
            for kind, pts, uid in sr_outlines(sr):
                g = outline_geom(kind, pts)
                if g is not None:
                    items.append((sr.name, kind, g, uid))
        except Exception:
            continue
    for seg in sorted(saved.glob("SEG-*.dcm")):
        try:
            for kind, m, uid in seg_masks(seg):
                g = mask_geom(m)
                if g is not None:
                    items.append((seg.name, kind, g, uid))
        except Exception:
            continue
    return items


def score_batch(saved: Path, truth: dict, pids: list[str], geoms_override=None) -> dict:
    """Continuous-area IoU: exact polygon overlap with the reference pixel squares (a half-covered pixel counts 0.5)."""
    items = geoms_override if geoms_override is not None else collect_geoms(saved)
    patients = {}
    tot_nod, tot_pass, tot_matched = 0, 0, 0
    all_ious = []
    for p in pids:
        t = truth[p]
        sop_map = t["viewer_slice_of_sop"]
        p_geoms = [(fn, kind, sop_map[uid], g, np.array(g.centroid.coords[0]), g.area)
                   for fn, kind, g, uid in items if uid in sop_map]
        per_nod = []
        for nd in t["nodules"]:
            rg = ref_geom(nd)
            rc = np.array(rg.centroid.coords[0])
            r_area = rg.area
            sl = nd["viewer_slice"]
            best = {"nodule": nd["nodule"], "slice": sl, "iou": 0.0, "pass": False, "matched": False,
                    "ref_area_px": round(r_area), "pred_area_px": 0, "area_ratio": 0.0, "centre_dist_px": None, "kind": None}
            for fn, kind, gsl, g, cen, area in p_geoms:
                if gsl != sl:
                    continue
                inter = g.intersection(rg).area
                iou = float(inter / max(g.union(rg).area, 1e-9))
                dist = float(np.linalg.norm(cen - rc))
                near = inter > 0 or dist <= max(15.0, np.sqrt(r_area / np.pi) * 2.0)
                if iou > best["iou"] or (best["iou"] == 0.0 and near and (best["centre_dist_px"] is None or dist < best["centre_dist_px"])):
                    best.update(iou=round(iou, 3), matched=near, pred_area_px=round(area, 1),
                                area_ratio=round(area / r_area, 2), centre_dist_px=round(dist, 1), kind=kind)
                    best["pass"] = iou >= 0.5
            per_nod.append(best)
            tot_nod += 1
            tot_pass += int(best["pass"])
            tot_matched += int(best["matched"])
            all_ious.append(best["iou"])
        p_pass = sum(x["pass"] for x in per_nod)
        patients[p] = {
            "patient": p,
            "nodules": len(per_nod),
            "passed": p_pass,
            "pass": p_pass == len(per_nod),
            "mean_iou": round(float(np.mean([x["iou"] for x in per_nod])), 3) if per_nod else 0.0,
            "saved_outlines": len(p_geoms),
            "per_nodule": per_nod,
        }
    return {
        "patients": patients,
        "patients_passed": sum(v["pass"] for v in patients.values()),
        "nodules": tot_nod,
        "nodules_passed": tot_pass,
        "matched": tot_matched,
        "mean_iou": round(float(np.mean(all_ious)), 3) if all_ious else 0.0,
        "pass": tot_pass == tot_nod,
    }


def self_test(truth_path: Path) -> None:
    from shapely.affinity import translate
    truth = json.loads(truth_path.read_text())
    pids = ["LIDC-IDRI-0011", "LIDC-IDRI-0004"]
    exact, shifted = [], []
    for p in pids:
        inv = {v: k for k, v in truth[p]["viewer_slice_of_sop"].items()}
        for nd in truth[p]["nodules"]:
            g = ref_geom(nd)
            exact.append(("ref", "POLYGON", g, inv[nd["viewer_slice"]]))
            shifted.append(("ref", "POLYGON", translate(g, -0.5, -0.5), inv[nd["viewer_slice"]]))
    # 1. Exact reference pixel squares -> IoU 1.0, all pass
    r1 = score_batch(Path("/nonexistent"), truth, pids, geoms_override=exact)
    assert r1["nodules_passed"] == r1["nodules"] == 8 and r1["mean_iou"] == 1.0, r1
    # 2. The same outlines moved half a pixel up and left -> lower IoU
    r2 = score_batch(Path("/nonexistent"), truth, pids, geoms_override=shifted)
    assert r2["mean_iou"] < 0.9, r2
    # 3. Empty -> 0 pass
    r3 = score_batch(Path("/nonexistent"), truth, pids, geoms_override=[])
    assert r3["nodules_passed"] == 0 and r3["mean_iou"] == 0.0, r3
    print(f"SCORER SELF-TEST OK: exact_iou={r1['mean_iou']}, half_pixel_shift_iou={r2['mean_iou']}, empty={r3['mean_iou']}")


if __name__ == "__main__":
    if sys.argv[1] == "test":
        self_test(Path(sys.argv[2]))
    elif sys.argv[1] == "score":
        saved, truth_p, pids, out_p = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4].split(","), Path(sys.argv[5])
        res = score_batch(saved, json.loads(truth_p.read_text()), pids)
        out_p.write_text(json.dumps(res, indent=1))
        print(json.dumps({k: res[k] for k in ("nodules_passed", "nodules", "matched", "mean_iou", "patients_passed")}))
