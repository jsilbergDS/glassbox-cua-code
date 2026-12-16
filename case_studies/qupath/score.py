"""Compare QuPath annotations (GeoJSON exported on the eval side by export_annotations.groovy)
against a CAMELYON17 ASAP XML outline. All coordinates are level-0 slide pixels. Needs shapely.
Usage: python case_studies/qupath/score.py <slide.xml | -> <export.geojson>   ("-" for a slide with no tumor)

Measures (MedFlowBench-style point hit, plus outline overlap and size):
  - point_hits: each saved point is inside a Tumor polygon and outside every Exclusion polygon
  - outline: IoU / Dice of the agent's largest polygon against the largest expert Tumor polygon
    (by area: "the largest metastasis"), and against the expert polygon it overlaps most
  - greatest dimension (max Feret diameter, mm) of the largest expert polygon, of the agent's
    largest polygon and of the agent's longest line. Size cut-offs follow the TNM rules the
    CAMELYON17 labels use: ITC <= 0.2 mm, micro > 0.2 to <= 2 mm, macro > 2 mm. (The real label
    also uses cell counts for ITC and treats nearby clusters as one, so a category answer is
    checked against the slide label in stages.csv, not against this size category.)
"""
import json
import sys
import xml.etree.ElementTree as ET
from itertools import combinations

from shapely.geometry import Polygon, shape
from shapely.ops import unary_union


def read_xml(path):
    groups = {"Tumor": [], "Exclusion": []}
    for a in ET.parse(path).getroot().iter("Annotation"):
        pts = [(float(c.get("X")), float(c.get("Y")))
               for c in sorted(a.iter("Coordinate"), key=lambda c: int(c.get("Order")))]
        if len(pts) >= 3:
            # CAMELYON17 uses "Tumor" and "Exclusion"; CAMELYON16 uses "_0"/"_1" and "_2".
            g = {"Tumor": "Tumor", "_0": "Tumor", "_1": "Tumor",
                 "Exclusion": "Exclusion", "_2": "Exclusion"}.get(a.get("PartOfGroup"))
            if g is None:
                raise ValueError(f"unknown outline group {a.get('PartOfGroup')!r} in {path}")
            groups[g].append(Polygon(pts).buffer(0))
    return groups


def feret_mm(geom, px_um):
    hull = geom.convex_hull
    coords = list(hull.exterior.coords) if hull.geom_type == "Polygon" else list(hull.coords)
    d = max((((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5 for (x1, y1), (x2, y2) in combinations(coords, 2)),
            default=0.0)
    return d * px_um / 1000.0


def category(mm):
    return "itc" if mm <= 0.2 else "micro" if mm <= 2.0 else "macro"


def _parts(g):
    return list(getattr(g, "geoms", None) or [g])


def score(xml_path, fc):
    """xml_path: the expert outline, or None for a slide without tumor. fc: exported GeoJSON."""
    px = fc["pixel_size_um"]
    geoms = [shape(f["geometry"]) for f in fc["features"]]
    points = [p for g in geoms if g.geom_type in ("Point", "MultiPoint") for p in _parts(g)]
    polys = [g.buffer(0) for g in geoms if g.geom_type in ("Polygon", "MultiPolygon")]
    lines = [g for g in geoms if g.geom_type in ("LineString", "MultiLineString")]
    out = {"pixel_size_um": px, "n_annotations": len(geoms), "n_points": len(points),
           "n_polygons": len(polys), "n_lines": len(lines),
           "geometry_types": sorted({g.geom_type for g in geoms})}
    if lines:
        longest = max(lines, key=lambda g: g.length)
        out["agent_line_mm"] = round(longest.length * px / 1000.0, 3)
    if polys:
        a = max(polys, key=lambda p: p.area)
        out["agent_polygon_area_mm2"] = round(a.area * px * px / 1e6, 4)
        out["agent_polygon_mm"] = round(feret_mm(a, px), 3)
    if xml_path is None:
        return out
    gt = read_xml(xml_path)
    excl = unary_union(gt["Exclusion"]) if gt["Exclusion"] else None
    tumor = [p.difference(excl) if excl is not None else p for p in gt["Tumor"]]
    tumor = [p for p in tumor if not p.is_empty]
    tumor_union = unary_union(tumor)
    out["n_gt_tumor_polygons"], out["n_gt_exclusions"] = len(tumor), len(gt["Exclusion"])
    biggest = max(tumor, key=lambda p: p.area)
    out["gt_largest_mm"] = round(feret_mm(biggest, px), 3)
    out["gt_largest_area_mm2"] = round(biggest.area * px * px / 1e6, 4)
    out["gt_max_dimension_any_mm"] = round(max(feret_mm(p, px) for p in tumor), 3)
    out["gt_category_by_size"] = category(out["gt_largest_mm"])
    out["point_hits"] = [bool(tumor_union.contains(p) and not (excl is not None and excl.contains(p)))
                         for p in points]
    out["point_hits_largest"] = [bool(biggest.contains(p)) for p in points]
    if polys:
        a = max(polys, key=lambda p: p.area)
        inter, union = a.intersection(biggest).area, a.union(biggest).area
        out["outline_iou_largest"] = round(inter / union, 4)
        out["outline_dice_largest"] = round(2 * inter / (a.area + biggest.area), 4)
        ref = max(tumor, key=lambda t: t.intersection(a).area)
        out["outline_iou_best"] = round(a.intersection(ref).area / a.union(ref).area, 4)
        out["agent_polygon_centroid_in_tumor"] = bool(tumor_union.contains(a.centroid))
    if lines:
        longest = max(lines, key=lambda g: g.length)
        mid = longest.interpolate(0.5, normalized=True)
        out["agent_line_mid_in_tumor"] = bool(tumor_union.contains(mid))
        out["agent_line_mid_in_largest"] = bool(biggest.contains(mid))
    return out


def main(xml_path, geojson_path):
    print(json.dumps(score(None if xml_path == "-" else xml_path, json.load(open(geojson_path))), indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
