"""Eval-side scorer for ABRA Oracle Annotation (t3_seg_* 50%-consensus masks, IoU >= 0.5) on OHIF v3.13.18.
Reads BOTH DICOM SR closed outlines (ELLIPSE, CIRCLE, POLYGON, POLYLINE) AND DICOM SEG binary masks saved to Orthanc.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pydicom
from skimage.draw import polygon as fill_polygon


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


def mask_from_outline(kind: str, pts, shape=(512, 512)) -> np.ndarray:
    m = np.zeros(shape, bool)
    if kind == "ELLIPSE" and len(pts) >= 4:
        (a1, a2, b1, b2) = [np.array(p, float) for p in pts[:4]]
        c = (a1 + a2) / 2
        ra, rb = np.linalg.norm(a2 - a1) / 2, np.linalg.norm(b2 - b1) / 2
        ang = np.arctan2(*(a2 - a1)[::-1])
        t = np.linspace(0, 2 * np.pi, 200)
        xs = c[0] + ra * np.cos(t) * np.cos(ang) - rb * np.sin(t) * np.sin(ang)
        ys = c[1] + ra * np.cos(t) * np.sin(ang) + rb * np.sin(t) * np.cos(ang)
    elif kind == "CIRCLE" and len(pts) >= 2:
        c, e = np.array(pts[0], float), np.array(pts[1], float)
        r = np.linalg.norm(e - c)
        t = np.linspace(0, 2 * np.pi, 200)
        xs, ys = c[0] + r * np.cos(t), c[1] + r * np.sin(t)
    else:
        if len(pts) < 3:
            return m
        xs, ys = np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
    xs = np.clip(xs, 0, shape[1] - 1)
    ys = np.clip(ys, 0, shape[0] - 1)
    rr, cc = fill_polygon(ys, xs, shape)
    m[rr, cc] = True
    return m


def ref_mask(nd: dict, shape=(512, 512)) -> np.ndarray:
    m = np.zeros(shape, bool)
    for c, r in nd["mask_pixels"]:
        m[r, c] = True
    return m


def collect_masks(saved: Path) -> list[tuple[str, str, np.ndarray, str | None]]:
    """Return [(file_name, kind, mask2d, ref_sop_uid), ...] for all saved SR and SEG objects."""
    items = []
    if not saved.exists():
        return items
    for sr in sorted(saved.glob("SR-*.dcm")):
        try:
            for kind, pts, uid in sr_outlines(sr):
                m = mask_from_outline(kind, pts)
                if m.any():
                    items.append((sr.name, kind, m, uid))
        except Exception:
            continue
    for seg in sorted(saved.glob("SEG-*.dcm")):
        try:
            for kind, m, uid in seg_masks(seg):
                items.append((seg.name, kind, m, uid))
        except Exception:
            continue
    return items


def score_batch(saved: Path, truth: dict, pids: list[str], masks_override=None) -> dict:
    items = masks_override if masks_override is not None else collect_masks(saved)
    patients = {}
    tot_nod, tot_pass, tot_matched = 0, 0, 0
    all_ious = []
    for p in pids:
        t = truth[p]
        sop_map = t["viewer_slice_of_sop"]
        # Filter masks belonging to this patient's CT slices
        p_masks = []
        for fn, kind, m, uid in items:
            if uid in sop_map:
                rr, cc = np.nonzero(m)
                cen = np.array([cc.mean(), rr.mean()])
                p_masks.append((fn, kind, sop_map[uid], m, cen, int(m.sum())))
        per_nod = []
        for nd in t["nodules"]:
            rm = ref_mask(nd)
            rc = np.array(nd["centre_px"], float)
            r_area = max(int(rm.sum()), 1)
            sl = nd["viewer_slice"]
            best = {"nodule": nd["nodule"], "slice": sl, "iou": 0.0, "pass": False, "matched": False,
                    "ref_area_px": r_area, "pred_area_px": 0, "area_ratio": 0.0, "centre_dist_px": None, "kind": None}
            for fn, kind, msl, m, cen, area in p_masks:
                if msl != sl:
                    continue
                inter = int((m & rm).sum())
                union = int((m | rm).sum())
                iou = float(inter / max(union, 1))
                dist = float(np.linalg.norm(cen - rc))
                near = inter > 0 or dist <= max(15.0, np.sqrt(r_area / np.pi) * 2.0)
                if iou > best["iou"] or (best["iou"] == 0.0 and near and (best["centre_dist_px"] is None or dist < best["centre_dist_px"])):
                    best.update(iou=round(iou, 3), pass_=iou >= 0.5, matched=near,
                                pred_area_px=area, area_ratio=round(area / r_area, 2),
                                centre_dist_px=round(dist, 1), kind=kind)
                    best["pass"] = best.pop("pass_")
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
            "saved_outlines": len(p_masks),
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
    truth = json.loads(truth_path.read_text())
    pids = ["LIDC-IDRI-0011", "LIDC-IDRI-0004"]
    # 1. Exact reference masks -> 1.0 IoU, all pass
    ref_items = []
    for p in pids:
        inv = {v: k for k, v in truth[p]["viewer_slice_of_sop"].items()}
        for nd in truth[p]["nodules"]:
            ref_items.append(("ref", "POLYGON", ref_mask(nd), inv[nd["viewer_slice"]]))
    r1 = score_batch(Path("/nonexistent"), truth, pids, masks_override=ref_items)
    assert r1["nodules_passed"] == r1["nodules"] == 8 and r1["mean_iou"] == 1.0, r1
    # 2. Reference polygons rasterized via mask_from_outline -> all pass
    poly_items = []
    for p in pids:
        inv = {v: k for k, v in truth[p]["viewer_slice_of_sop"].items()}
        for nd in truth[p]["nodules"]:
            poly_items.append(("refp", "POLYGON", mask_from_outline("POLYGON", nd["reference_polygon"]), inv[nd["viewer_slice"]]))
    r2 = score_batch(Path("/nonexistent"), truth, pids, masks_override=poly_items)
    assert r2["nodules_passed"] == 8 and r2["mean_iou"] > 0.85, r2
    # 3. Empty -> 0 pass
    r3 = score_batch(Path("/nonexistent"), truth, pids, masks_override=[])
    assert r3["nodules_passed"] == 0 and r3["mean_iou"] == 0.0, r3
    print(f"SCORER SELF-TEST OK: exact_iou={r1['mean_iou']}, poly_iou={r2['mean_iou']}, empty={r3['mean_iou']}")


if __name__ == "__main__":
    if sys.argv[1] == "test":
        self_test(Path(sys.argv[2]))
    elif sys.argv[1] == "score":
        saved, truth_p, pids, out_p = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4].split(","), Path(sys.argv[5])
        res = score_batch(saved, json.loads(truth_p.read_text()), pids)
        out_p.write_text(json.dumps(res, indent=1))
        print(json.dumps({k: res[k] for k in ("nodules_passed", "nodules", "matched", "mean_iou", "patients_passed")}))
