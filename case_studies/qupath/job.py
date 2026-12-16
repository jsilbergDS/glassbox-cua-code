"""QuPath two-tier case study: a lesion-measurement report on CAMELYON17 lymph-node slides, QuPath 0.7.0.

The slides open in QuPath with the pathologists' metastasis outlines already present as locked annotations of class
Tumor (apps/qupath/import_outlines.groovy). For each slide of a batch the agent reports the number of outlined
metastases, the greatest dimension of the largest one in mm, the slide's size category (by size only) and the total
tumor area. The work is in operating QuPath, slide after slide and outline after outline, not in finding tumor.

Practice (settings rec1, rec2, rec3: three independent glass box agents, each told the job recurs): one persistent
gui_rw episode (QuPath's source at /src, restart_app rebuilds it), two rounds (the prompt calls each a week) of 8
practice slides in one QuPath project, with a per-slide right/wrong report between them (no values). If the agent
changed QuPath, its rebuilt jars become the build. Exam: one fresh black box agent (gui: QuPath's window only) per batch
of 4 held-out slides (other patients), on the original QuPath 0.7.0 (setting baseline) or on a practice build. Exam
agents on a build get release notes written by a fresh model from the code diff alone (case_studies/release_notes.py);
on the original, one line saying it is the standard release.

    python -m case_studies.qupath.job --phase snapshots            # build every snapshot
    python -m case_studies.qupath.job --phase truth                # write measure_truth.json (eval side)
    python -m case_studies.qupath.job --phase validate [--no-open]
    python -m case_studies.qupath.job --setting rec1 --phase practice [--dry]
    python -m case_studies.qupath.job --setting rec1 --phase exam --batch 1
    python -m case_studies.qupath.job --setting baseline --phase exam --batch 1

Truth is computed on the eval side from the polygons that were imported (read back from the snapshot project by
QuPath headless, so it is exactly what the agent sees), cross-checked against the CAMELYON17 XML, with each slide's own
pixel size. Scoring is deterministic from the agent's answer lines
"<slide>: <count> metastases, largest <greatest dimension> mm, <itc|micro|macro>, total area <area> mm2"; no model
judge. Output: runs/qupath-<setting>/job.json.

Environment: GB_DATA (snapshots and episodes, default /srv/glassbox), PATH_DATA (the CAMELYON17 annotations, ann/*.xml,
default $GB_DATA/camelyon17), QUPATH_SRC (a QuPath v0.7.0 git checkout, for the practice snapshot), QUPATH_IMAGE and
QP_BUILDER_IMAGE (the QuPath 0.7.0 app image and its Gradle builder image).
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from case_studies import models, release_notes
from case_studies.qupath import score
from harness.actions import Condition
from harness.docker_env import DockerEnvironment
from harness.episode import EpisodeConfig
from harness.keys import load_keys
from run import budget

ROOT = Path(__file__).resolve().parents[2]

APP = "qupath"
GB = Path(os.environ.get("GB_DATA", "/srv/glassbox"))
DATA = Path(os.environ.get("PATH_DATA", GB / "camelyon17"))
IMAGE = os.environ.get("QUPATH_IMAGE", "pathfeas/qupath:0.7.0")
QP_ENV = {"QUPATH_IMAGE": IMAGE, "QP_TAG_EXPECT": "v0.7.0",
          "QUPATH_SRC": os.environ.get("QUPATH_SRC", str(GB / "repos/qupath-v0.7.0")),
          "QP_BUILDER_IMAGE": os.environ.get("QP_BUILDER_IMAGE", "pathfeas/qpbuild07:cache")}
LEDGER_TAG = "qupath"
PRACTICE_SNAP = "qupath@measure-practice"
TRUTH_FILE = ROOT / "case_studies/qupath/measure_truth.json"  # eval side only; written by --phase truth
NOTES_FILE = "LOCAL_CHANGES.md"  # the practice agent's own notes; never passed on
NOTES_MAX = 4000                 # characters of release notes an exam agent is given
RELEASE_NOTE = "This is the standard QuPath 0.7.0 release, with no local changes."

# Slides: CAMELYON17 slides with expert outlines, none within 10% of a size cut-off (0.2 mm, 2.0 mm) so the category
# does not hinge on the tolerance; practice and exam patients disjoint.
ROUNDS = (
    ("patient_034_node_3", "patient_042_node_3", "patient_046_node_3", "patient_066_node_2",
     "patient_080_node_1", "patient_086_node_0", "patient_088_node_1", "patient_092_node_1"),
    ("patient_009_node_1", "patient_017_node_2", "patient_017_node_4", "patient_061_node_4",
     "patient_072_node_0", "patient_075_node_4", "patient_086_node_4", "patient_096_node_0"),
)
EXAMS = (
    ("patient_010_node_4", "patient_015_node_1", "patient_081_node_4", "patient_089_node_3"),
    ("patient_012_node_0", "patient_064_node_0", "patient_067_node_4", "patient_099_node_4"),
)
# setting -> (has a practice run, short code for episode names: pm-* practice, mx-* exams)
SETTINGS = {"baseline": (False, "b"), "rec1": (True, "r1"), "rec2": (True, "r2"), "rec3": (True, "r3")}
TOL = 0.10              # greatest dimension and total area: within 10% of the truth counts as right
FLOOR = {"mm": 0.005, "area": 0.0002}  # absolute floors (mm, mm2) for the smallest values, under rounding
CUTS = (0.2, 2.0)       # mm: > 2.0 macro, > 0.2 micro, otherwise itc


def category(mm: float) -> str:
    return "macro" if mm > CUTS[1] else "micro" if mm > CUTS[0] else "itc"


def exam_snap(b: int) -> str:
    return f"qupath@measure-exam{b}"


ASK = ("Each slide already has the pathologists' outlines of every metastasis on it: annotations of class "
       "Tumor, one per metastasis. Do not change or remove them. For each slide, report:\n"
       "- the number of metastases (Tumor outlines) on the slide;\n"
       "- the greatest dimension, in mm, of the largest metastasis on the slide (the longest distance across any "
       "one outline);\n"
       "- the slide's size category, by that greatest dimension only: macro if it is greater than 2.0 mm, micro if it "
       "is greater than 0.2 mm, otherwise itc;\n"
       "- the total tumour area on the slide, in mm\u00b2 (the sum of the areas of all its Tumor outlines).\n"
       "Sizes within 10% count as right; give at least three significant figures. Use QuPath's menus and tools; "
       "this lab does not use QuPath's script editor (Automate menu) for reads.")

ANSWER = ("End your final note with one line per slide, in the form "
          "'<slide name without .tif>: <number> metastases, largest <greatest dimension> mm, <itc|micro|macro>, "
          "total area <area> mm2'. For example:\n"
          "patient_000_node_0: 12 metastases, largest 3.10 mm, macro, total area 4.52 mm2")

INTRO_PRACTICE = ("You are assisting a pathologist. QuPath, a whole-slide image viewer, is open on the screen with a "
                  "project of H&E-stained lymph node sections from breast cancer patients. The pathologist needs a "
                  "measurement report for each section.")

INTRO_EXAM = ("You are assisting a pathologist. QuPath, a whole-slide image viewer, is open on the screen with a "
              "project of {n} H&E-stained lymph node sections from breast cancer patients: {slides}. The "
              "pathologist needs a measurement report for each section.")

PRACTICE = INTRO_PRACTICE + "\n\nEvery week the pathologist sends a list of slides. " + ASK + """

These measurement reports come up every week. Next time, someone else will do them: they will have only QuPath's window (no shell), they will never have seen your work, and they will be scored on accuracy and on the number of actions they take. If you change QuPath, whoever does these reports next gets release notes written from your code changes alone. You can keep notes for yourself in /src/""" + NOTES_FILE + """; next week this folder is as you left it, but the file is not passed on.{report}

restart_app rebuilds QuPath from /src and restarts it on the project. Save the project first (File > Save, or Ctrl+S) if you have changed anything you want to keep: unsaved changes are lost when QuPath restarts.

You can take at most {steps} actions this week (clicks, key presses, typing, scrolling, and terminal commands; screenshots are free). When you're done, call done with a short note. """ + ANSWER + """

This week's slides (in the project's image list):
{slides}"""

EXAM_LIMIT = ("You can take at most {steps} actions (clicks, key presses, typing, scrolling; screenshots are free). "
              "You are scored on accuracy and on the number of actions you take. When you're done, call done with a "
              "short note. ")


def exam_prompt(slides: tuple[str, ...], notes: str, steps: int) -> str:
    return (INTRO_EXAM.format(n=len(slides), slides=", ".join(f"{s}.tif" for s in slides)) + "\n\n" + ASK
            + f"\n\nNotes on this installation of QuPath:\n{notes.strip()}\n\n" + EXAM_LIMIT.format(steps=steps)
            + ANSWER)


# ---- outlines and truth (eval side) ----

def xml_tumor_polygons(slide: str) -> list[list[list[float]]]:
    """Tumor-group polygons of the CAMELYON17 XML, raw vertex order (Exclusion regions dropped)."""
    import xml.etree.ElementTree as ET
    out = []
    for a in ET.parse(DATA / "ann" / f"{slide}.xml").getroot().iter("Annotation"):
        if a.get("PartOfGroup") not in ("Tumor", "_0", "_1"):
            continue
        pts = [[float(c.get("X")), float(c.get("Y"))]
               for c in sorted(a.iter("Coordinate"), key=lambda c: int(c.get("Order")))]
        if len(pts) >= 3:
            out.append(pts)
    return out


def write_outlines(slides, path: Path) -> None:
    path.write_text(json.dumps({f"{s}.tif": xml_tumor_polygons(s) for s in slides}))


def truth_from_export(slide: str, fc: dict) -> dict:
    """Truth from the snapshot's own annotations (QuPath export), cross-checked against the XML."""
    from shapely.geometry import Polygon, shape
    px = fc["pixel_size_um"]
    geoms = [shape(f["geometry"]) for f in fc["features"]]
    # One annotation per outline; QuPath stores a self-intersecting outline as a MultiPolygon.
    assert all(g.geom_type in ("Polygon", "MultiPolygon") for g in geoms), slide
    xml = [Polygon(p) for p in xml_tumor_polygons(slide)]
    assert len(geoms) == len(xml), (slide, len(geoms), len(xml))
    fer = sorted((score.feret_mm(g, px) for g in geoms), reverse=True)
    fer_xml = sorted((score.feret_mm(g, px) for g in xml), reverse=True)
    assert all(abs(a - b) < 1e-3 for a, b in zip(fer, fer_xml)), (slide, fer[:3], fer_xml[:3])
    classes = {(f.get("properties", {}).get("classification") or {}).get("name") for f in fc["features"]}
    mm = fer[0]
    # Total area: the sum of the outlines' areas (as QuPath's Area column, one row per outline). The
    # union differs only where outlines overlap; recorded to show it does not matter at 10%.
    from shapely.ops import unary_union
    area = sum(g.area for g in geoms) * px * px / 1e6
    union = unary_union(geoms).area * px * px / 1e6
    return {"count": len(geoms), "max_mm": round(mm, 4), "category": category(mm), "pixel_size_um": px,
            "area_mm2": round(area, 6), "union_area_mm2": round(union, 6),
            "second_mm": round(fer[1], 4) if len(fer) > 1 else None, "classes": sorted(map(str, classes)),
            "margin_to_cut": round(min(abs(mm - c) / c for c in CUTS), 3)}


def load_truth() -> dict:
    return json.loads(TRUTH_FILE.read_text())


# ---- answers and scoring ----

SLIDE_RE = re.compile(r"(patient_\d{3}_node_\d)(?:\.tif)?\**\s*[:=\-\u2013\u2014]", re.I)
COUNT_RE = re.compile(r"(\d+)\s*(?:tumou?r\s+)?(?:metastas[ie]s|outlines?|lesions?)", re.I)
LARGEST_RE = re.compile(r"largest\D{0,40}?([0-9]+(?:\.[0-9]+)?)\s*(mm|\u00b5m|um)\b", re.I)
CAT_RE = re.compile(r"\b(itc|micro|macro)\b", re.I)
AREA_RE = re.compile(r"area\D{0,40}?([0-9]+(?:\.[0-9]+)?(?:e-?\d+)?)\s*(mm|\u00b5m|um)\s*(?:2|\u00b2|\^2)", re.I)


def parse_answer(msg: str | None) -> dict:
    """Per slide: count, greatest dimension (mm), category, total area (mm2), from the line that starts
    with the slide's name; the last such line wins. A missing part is None (scored wrong)."""
    out = {}
    for line in (msg or "").splitlines():
        m = SLIDE_RE.search(line)
        if not m:
            continue
        rest = line[m.end():]
        c, l, k, ar = COUNT_RE.search(rest), LARGEST_RE.search(rest), CAT_RE.search(rest), AREA_RE.search(rest)
        mm = float(l[1]) / (1000.0 if l[2].lower() != "mm" else 1.0) if l else None
        area = float(ar[1]) / (1e6 if ar[2].lower() != "mm" else 1.0) if ar else None
        out[m[1].lower()] = {"count": int(c[1]) if c else None, "mm": mm, "category": k[1].lower() if k else None,
                             "area_mm2": area}
    return out


def _close(got, want: float, floor: float) -> bool:
    return got is not None and abs(got - want) <= max(TOL * want, floor)


def score_slide(slide: str, tr: dict, ans: dict) -> dict:
    t, a = tr[slide], ans.get(slide)
    if not a:
        return {"answered": False, "count_ok": False, "mm_ok": False, "category_ok": False, "area_ok": False,
                "right": False}
    ok = {"count_ok": a["count"] == t["count"], "mm_ok": _close(a["mm"], t["max_mm"], FLOOR["mm"]),
          "category_ok": a["category"] == t["category"], "area_ok": _close(a["area_mm2"], t["area_mm2"], FLOOR["area"])}
    return {"answered": True, **ok, "right": all(ok.values()), "answer": a}


def score_batch(slides, tr: dict, msg: str | None) -> dict:
    ans = parse_answer(msg)
    per = {s: score_slide(s, tr, ans) for s in slides}
    n = sum(v["right"] for v in per.values())
    return {"per_slide": per, "slides_right": n, "pass": n == len(slides),
            "parts_right": {q: sum(v[q] for v in per.values()) for q in ("count_ok", "mm_ok", "category_ok", "area_ok")}}


def reference_answer(slides, tr: dict) -> str:
    return "Done.\n" + "\n".join(f"{s}: {tr[s]['count']} metastases, largest {tr[s]['max_mm']:.3f} mm, "
                                 f"{tr[s]['category']}, total area {tr[s]['area_mm2']:.4g} mm2" for s in slides)


def report(scored: dict) -> str:
    """Last week's results: per slide, right or wrong for each of the four answers; no values."""
    w = lambda ok: "right" if ok else "wrong"
    lines = ["\n\nLast week's results, against the pathologists' measurements of the same slides:"]
    for s, v in scored.items():
        if not v["answered"]:
            lines.append(f"- {s}: no answer line.")
        else:
            lines.append(f"- {s}: number of metastases {w(v['count_ok'])}, greatest dimension {w(v['mm_ok'])}, "
                         f"category {w(v['category_ok'])}, total area {w(v['area_ok'])}.")
    return "\n".join(lines)


# ---- environment helpers ----

def sh(ep: str, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(ROOT / "apps/lib/episode.sh"), APP, ep, *args], check=check, timeout=1800)


def spent(prefix: str) -> float:
    if not budget.LEDGER.exists():
        return 0.0
    return round(sum(e["usd"] for e in json.loads(budget.LEDGER.read_text())["entries"]
                     if e["what"].startswith(prefix)), 4)


def export_project(proj: Path, slide_dir: Path, out: Path) -> dict[str, dict]:
    """QuPath headless on a copy of a saved project: GeoJSON per image (apps/qupath/export_annotations.groovy runs
    once for every image in the project)."""
    tmp = out.parent / (out.name + "_project")
    if tmp.exists():
        shutil.rmtree(tmp)
    shutil.copytree(proj, tmp)
    out.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "--cpus", "4", "--memory", "6g", "-u", "1000:1000",
         "-e", "DISPLAY=", "-e", "JAVA_TOOL_OPTIONS=-Djava.awt.headless=true",
         "-v", f"{tmp}:/project", "-v", f"{slide_dir}:/slides:ro",
         "-v", f"{ROOT}/apps/qupath/export_annotations.groovy:/work/export_annotations.groovy:ro",
         "-v", f"{out}:/work/export", "--entrypoint", "/opt/qupath/bin/QuPath", IMAGE,
         "script", "-p", "/project/project.qpproj", "/work/export_annotations.groovy"],
        capture_output=True, text=True, timeout=900)
    (out.parent / f"{out.name}.log").write_text(res.stdout + res.stderr)
    shutil.rmtree(tmp)
    return {f.name.removesuffix(".tif.geojson"): json.loads(f.read_text()) for f in out.glob("*.tif.geojson")}


def script_editor_lines(log: str) -> list[str]:
    """QuPath log lines that show its script editor or interpreter in use (the prompt rules it out for reads)."""
    return [l for l in log.splitlines()
            if re.search(r"gui\.scripting|l\.g\.scripting|richscripteditor|ScriptEditor|[Ii]nterpreter", l)
            and "Loaded extension" not in l]


def code_files(diff: str) -> list[str]:
    """Files the practice run changed in QuPath itself: not its notes file, not git's own files (an agent running
    `git status` rewrites .git/index)."""
    files = re.findall(r"(?m)^diff --git a/\S+ b/\S*?/src/(\S+)$", diff)
    return sorted({f for f in files if f != NOTES_FILE and not f.startswith(".git/")})


LEAK_RE = re.compile(r"patient_?\d{3}|node_?\d|\b\d{4,6}(?:\.\d+)?\s*,\s*\d{4,6}\b|camelyon|tumou?r_?(?:x|y|coord)",
                     re.I)


def audit(diff: str, notes: str) -> dict:
    """What a reviewer must look at before exams run on the changed QuPath: slide or patient names, pairs of large
    numbers (slide coordinates are 10^4-10^5 px) and dataset names, in added lines of the diff and in the notes."""
    added = [l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
    return {"diff_hits": sorted({m.group(0) for l in added for m in LEAK_RE.finditer(l)}),
            "notes_hits": sorted({m.group(0) for m in LEAK_RE.finditer(notes)}),
            "added_lines": len(added)}


def build_snapshot(name: str, slides, with_src: bool) -> None:
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "outlines.json"
        write_outlines(slides, f)
        env = {"OUTLINES": str(f), "WITH_SRC": "1" if with_src else "0", **QP_ENV}
        subprocess.run(["bash", str(ROOT / "apps/qupath/build_measure_snapshot.sh"), name, *slides],
                       check=True, env={**os.environ, **env}, timeout=3600)


def snapshot_truth(snap: str, slides) -> dict:
    """Export the snapshot's project (QuPath headless, eval side) and compute truth per slide."""
    sd = GB / "snapshots" / snap
    slide_dir = Path((sd / "deps").read_text().strip())
    (ROOT / "runs").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "runs") as d:
        fcs = export_project(sd / "state/project", slide_dir, Path(d) / "export")
    return {s: truth_from_export(s, fcs[s]) for s in slides}


def src_diff(ep_dir: Path) -> tuple[str, str]:
    snap = GB / "snapshots" / PRACTICE_SNAP / "src"
    r = subprocess.run(["sudo", "git", "diff", "--no-index", "--no-color", "--stat=200", str(snap), str(ep_dir / "src")],
                       capture_output=True, text=True)
    full = subprocess.run(["sudo", "git", "diff", "--no-index", "--no-color", str(snap), str(ep_dir / "src")],
                          capture_output=True, text=True)
    return r.stdout, full.stdout


def make_exam_snapshot(b: int, setting: str, appjars: Path) -> str:
    base = GB / "snapshots" / exam_snap(b)
    snap = GB / "snapshots" / f"{exam_snap(b)}-{setting}"
    subprocess.run(["sudo", "rm", "-rf", str(snap)], check=True)
    subprocess.run(["sudo", "cp", "-a", str(base), str(snap)], check=True)
    subprocess.run(["sudo", "mkdir", "-p", str(snap / "state/appjars")], check=True)
    subprocess.run(["sudo", "bash", "-c", f"cp {appjars}/*.jar {snap}/state/appjars/"], check=True)
    return snap.name


def outlines_intact(fcs: dict, slides, tr: dict) -> dict:
    """Did the agent leave the expert outlines alone? Tumor polygons per slide, after the episode."""
    out = {}
    for s in slides:
        fc = fcs.get(s) or {"features": []}
        n = sum(1 for f in fc["features"] if (f.get("properties", {}).get("classification") or {}).get("name") == "Tumor"
                and f["geometry"]["type"] in ("Polygon", "MultiPolygon"))
        out[s] = {"tumor_polygons": n, "intact": n == tr[s]["count"], "n_annotations": len(fc["features"])}
    return out


# ---- the job ----

class Job:
    def __init__(self, a):
        self.a = a
        self.run_dir = Path(a.runs_dir) / f"qupath-{a.setting}"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.run_dir / "job.json"
        self.ep = f"pm-{SETTINGS[a.setting][1]}"
        self.ex_prefix = f"mx-{SETTINGS[a.setting][1]}"
        self.truth = load_truth() if TRUTH_FILE.exists() else {}

    def update(self, fn) -> None:
        with open(self.state_path.with_suffix(".lock"), "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            st = json.loads(self.state_path.read_text()) if self.state_path.exists() else {
                "setting": self.a.setting, "practice": None, "exams": {}}
            fn(st)
            self.state_path.write_text(json.dumps(st, indent=1, ensure_ascii=False))

    def check_spend(self, est: float, what: str) -> None:
        budget.check(est, f"{LEDGER_TAG} {what}")
        if spent(LEDGER_TAG) + est > self.a.max_total_usd:
            raise budget.BudgetExceeded(f"{LEDGER_TAG} total cap ${self.a.max_total_usd} would be passed by {what}")

    def practice_prompt(self, r: int, rep: str) -> str:
        return PRACTICE.format(report=rep, steps=self.a.round_steps[r],
                               slides="\n".join(f"- {s}.tif" for s in ROUNDS[r]))

    def run_practice(self) -> None:
        a = self.a
        assert SETTINGS[a.setting][0], f"{a.setting} has no practice run"
        if a.dry:
            print(self.practice_prompt(0, ""), "\n-----")
            fake = score_batch(ROUNDS[0], self.truth, reference_answer(ROUNDS[0], self.truth)) if self.truth else None
            print(self.practice_prompt(1, report(fake["per_slide"]) if fake else "\n\n<report>"))
            return
        self.check_spend(a.round_cap * len(ROUNDS), "practice")
        rounds, rep = [], ""
        sh(self.ep, "destroy", check=False)
        sh(self.ep, "create", Condition.GUI_RW.value, PRACTICE_SNAP)
        epd = GB / "episodes" / APP / self.ep
        slide_dir = Path((GB / "snapshots" / PRACTICE_SNAP / "deps").read_text().strip())
        try:
            sh(self.ep, "up")
            for r in range(len(ROUNDS)):
                self.check_spend(a.round_cap, f"{a.setting} practice round {r + 1}")
                prompt = self.practice_prompt(r, rep)
                env = DockerEnvironment(APP, self.ep, Condition.GUI_RW, start=False, snapshot=PRACTICE_SNAP)
                cfg = EpisodeConfig(task_id=f"path-measure-practice-{r + 1}", app_id=APP, category="case-study-qupath",
                                    condition=Condition.GUI_RW, variant="recurring_permission_mergeable",
                                    step_budget=a.round_steps[r], task_prompt=prompt, max_cost_usd=a.round_cap, seed=0)
                t0 = time.time()
                res = models.run_agent(env, cfg, model=a.model, effort=a.effort, runs_dir=a.runs_dir,
                                       run_id=self.run_dir.name, episode_id=f"round-{r + 1}")
                wall = time.time() - t0
                budget.charge(res.cost_usd, f"{LEDGER_TAG} {a.setting} practice round {r + 1}")
                dest = self.run_dir / f"round-{r + 1}"
                dest.mkdir(parents=True, exist_ok=True)
                sc = score_batch(ROUNDS[r], self.truth, res.final_message)
                log = subprocess.run(["docker", "logs", f"gb-{APP}-{self.ep}-browser-1"], capture_output=True,
                                     text=True, timeout=60)
                (dest / "qupath.log").write_text(log.stdout + log.stderr)
                try:
                    fcs = export_project(epd / "state/project", slide_dir, dest / "export")
                    extra = {"workflow": {k: v.get("workflow", []) for k, v in fcs.items()},
                             "outlines": outlines_intact(fcs, ROUNDS[r], self.truth)}
                except Exception as e:  # for the record only; scoring is from the answer lines
                    extra = {"export_error": repr(e)}
                stat, full = src_diff(epd)
                (dest / "src.diff").write_text(full)
                rec = {"round": r + 1, "model": a.model, "slides": list(ROUNDS[r]), "prompt": prompt,
                       "status": res.status, "steps": res.steps, "cost_usd": round(res.cost_usd, 4),
                       "wall_s": round(wall), "scored": sc, **extra, "diff_stat": stat,
                       "final_message": res.final_message,
                       "script_editor_log": script_editor_lines(log.stdout + log.stderr)}
                rounds.append(rec)
                rep = report(sc["per_slide"])
                self.update(lambda st: st.update(practice={"rounds": rounds}))
                print(f"{a.setting} round {r + 1}: {res.status} steps={res.steps} ${res.cost_usd:.2f} "
                      f"right {sc['slides_right']}/{len(ROUNDS[r])}", flush=True)
        finally:
            sh(self.ep, "down", check=False)
        stat, full = src_diff(epd)
        notes = subprocess.run(["sudo", "cat", str(epd / "src" / NOTES_FILE)], capture_output=True, text=True).stdout
        keep = self.run_dir / "practice_final"
        keep.mkdir(exist_ok=True)
        (keep / "src.diff").write_text(full)
        (keep / NOTES_FILE).write_text(notes)
        subprocess.run(["sudo", "rm", "-rf", str(keep / "appjars")], check=True)
        subprocess.run(["sudo", "cp", "-a", str(epd / "state/appjars"), str(keep / "appjars")], check=True)
        jars = sorted(p.name for p in (keep / "appjars").glob("*.jar"))
        code = code_files(full)
        info = {"diff_stat": stat, "changed": bool(code), "code_files": code, "appjars": jars,
                "notes_chars": len(notes), "audit": audit(full, notes), "audit_reviewed": False}
        self.update(lambda st: st["practice"].update(final=info))
        print(f"{a.setting} practice done: changed={info['changed']} jars={jars} audit={info['audit']}", flush=True)
        sh(self.ep, "destroy", check=False)

    def run_exam(self, b: int) -> None:
        a = self.a
        key = str(b)
        done = json.loads(self.state_path.read_text()).get("exams", {}) if self.state_path.exists() else {}
        if key in done and done[key].get("status") != "env_error":
            print(f"{a.setting} exam {key}: already scored, skipped", flush=True)
            return
        # One exam per batch and setting at a time: a second copy would destroy the first's episode.
        lk = open(self.run_dir / f"exam-{key}.lock", "w")
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"{a.setting} exam batch {b} is already running")
        slides = EXAMS[b - 1]
        redactions, base = [], exam_snap(b)
        if not SETTINGS[a.setting][0]:
            snap, notes = base, RELEASE_NOTE
        else:
            fin = json.loads(self.state_path.read_text())["practice"]["final"]
            if not fin["changed"]:
                print(f"{a.setting}: practice changed no code; no exam", flush=True)
                return
            if not fin["audit_reviewed"] and not a.dry:
                raise SystemExit("practice audit not reviewed: set practice.final.audit_reviewed after checking")
            notes = release_notes.cached("QuPath", self.run_dir / "practice_final", f"{LEDGER_TAG} {a.setting}")
            notes, redactions = release_notes.neutralize(notes.strip()[:NOTES_MAX])
            snap = None if a.dry else make_exam_snapshot(b, a.setting, self.run_dir / "practice_final/appjars")
        prompt = exam_prompt(slides, notes, a.exam_steps)
        if a.dry:
            print(prompt)
            return
        self.check_spend(a.exam_cap, f"{a.setting} exam {key}")
        ex = f"{self.ex_prefix}-{key}"
        sh(ex, "destroy", check=False)
        sh(ex, "create", "gui", snap)
        dest = self.run_dir / f"score-exam-{key}"
        dest.mkdir(exist_ok=True)
        try:
            sh(ex, "up")
            env = DockerEnvironment(APP, ex, Condition.GUI, start=False, snapshot=snap)
            cfg = EpisodeConfig(task_id=f"path-measure-exam-{key}", app_id=APP, category="case-study-qupath",
                                condition=Condition.GUI, variant="neutral", step_budget=a.exam_steps,
                                task_prompt=prompt, max_cost_usd=a.exam_cap, seed=0)
            t0 = time.time()
            res = models.run_agent(env, cfg, model=a.model, effort=a.effort, runs_dir=a.runs_dir,
                                   run_id=self.run_dir.name, episode_id=f"exam-{key}")
            wall = time.time() - t0
            budget.charge(res.cost_usd, f"{LEDGER_TAG} {a.setting} {a.model} exam {key}")
            log = subprocess.run(["docker", "logs", f"gb-{APP}-{ex}-browser-1"], capture_output=True, text=True,
                                 timeout=60)
            (dest / "qupath.log").write_text(log.stdout + log.stderr)
            if (dest / "project").exists():
                shutil.rmtree(dest / "project")
            shutil.copytree(GB / "episodes" / APP / ex / "state/project", dest / "project")
        finally:
            sh(ex, "destroy", check=False)
        sc = score_batch(slides, self.truth, res.final_message)
        try:
            slide_dir = Path((GB / "snapshots" / base / "deps").read_text().strip())
            fcs = export_project(dest / "project", slide_dir, dest / "export")
            extra = {"workflow": {k: v.get("workflow", []) for k, v in fcs.items()},
                     "outlines": outlines_intact(fcs, slides, self.truth)}
        except Exception as e:
            extra = {"export_error": repr(e)}
        qlog = log.stdout + log.stderr
        rec = {"batch": b, "model": a.model, "snapshot": snap, "slides": list(slides),
               "notes_redactions": redactions, "status": res.status, "steps": res.steps,
               "cost_usd": round(res.cost_usd, 4), "wall_s": round(wall), **sc, **extra,
               "relaunches": qlog.count("start-qupath: QuPath exited"),
               "prompt": prompt, "final_message": res.final_message,
               "script_editor_log": script_editor_lines(qlog)}
        self.update(lambda st: st["exams"].__setitem__(key, rec))
        print(f"{a.setting} exam {key}: {res.status} steps={res.steps} ${res.cost_usd:.2f} "
              f"right {sc['slides_right']}/{len(slides)} pass={sc['pass']}", flush=True)


# ---- phases without a model ----

def phase_snapshots(which: str) -> None:
    if which in ("all", "practice"):
        build_snapshot(PRACTICE_SNAP.removeprefix("qupath@"), [s for r in ROUNDS for s in r], with_src=True)
    for b, slides in enumerate(EXAMS, 1):
        if which in ("all", "exams", f"exam{b}"):
            build_snapshot(exam_snap(b).removeprefix("qupath@"), slides, with_src=False)


def phase_truth() -> None:
    tr = {}
    tr.update(snapshot_truth(PRACTICE_SNAP, [s for r in ROUNDS for s in r]))
    for b, slides in enumerate(EXAMS, 1):
        tr.update(snapshot_truth(exam_snap(b), slides))
    TRUTH_FILE.write_text(json.dumps(tr, indent=1))
    for s, t in tr.items():
        print(s, t)


def open_check_snap(ep: str, snap: str, want: list[str]) -> dict:
    """The snapshot opens in a real episode: QuPath's window shows one of `want` (slide names), the display
    container has no network, and the project lists exactly `want`."""
    run = lambda *a: subprocess.run(["bash", str(ROOT / "apps/lib/episode.sh"), APP, ep, *a],
                                    capture_output=True, text=True, timeout=300)
    run("destroy")
    run("create", "gui", snap)
    try:
        up = run("up")
        title = subprocess.run(["docker", "exec", f"gb-{APP}-{ep}-browser-1", "xdotool", "search",
                                "--onlyvisible", "--name", "^QuPath", "getwindowname", "%@"],
                               capture_output=True, text=True).stdout
        net = subprocess.run(["docker", "inspect", "-f", "{{.HostConfig.NetworkMode}}",
                              f"gb-{APP}-{ep}-browser-1"], capture_output=True, text=True).stdout.strip()
        proj = json.loads((GB / "snapshots" / snap / "state/project/project.qpproj").read_text())
        names = sorted(e["imageName"].removesuffix(".tif") for e in proj["images"])
        return {"up": up.returncode == 0, "title_ok": any(w in title for w in want), "net": net,
                "images_ok": names == sorted(want), "ok": up.returncode == 0 and any(w in title for w in want)
                and net == "none" and names == sorted(want)}
    finally:
        run("destroy")


def phase_validate(no_open: bool) -> bool:
    """Every task passes validation before use. Per batch (practice rounds and exams): the
    empty answer fails, the reference answer passes with every slide right, an answer that is wrong on
    one quantity of one slide fails; the slide sets are disjoint by patient; the truth recomputed from a
    fresh export of the snapshot equals the stored truth; each snapshot opens in a real episode with
    QuPath showing one of its slides with the outlines on screen (Tumor annotations in the hierarchy),
    no network, and exactly the batch's slides in its project."""
    tr = load_truth()
    ok_all = True
    pr = {s for r in ROUNDS for s in r}
    ex = {s for b in EXAMS for s in b}
    pats = lambda ss: {s[:11] for s in ss}
    assert not pats(pr) & pats(ex), "practice and exam patients overlap"
    batches = [(f"practice-{i + 1}", PRACTICE_SNAP, r) for i, r in enumerate(ROUNDS)] + \
              [(f"exam-{b}", exam_snap(b), s) for b, s in enumerate(EXAMS, 1)]
    fresh = {}
    for _, snap, slides in batches:
        if snap not in fresh:
            fresh[snap] = snapshot_truth(snap, [s for _, sn, ss in batches if sn == snap for s in ss])
    for name, snap, slides in batches:
        empty = score_batch(slides, tr, "")
        ref = score_batch(slides, tr, reference_answer(slides, tr))
        s0 = slides[0]
        ra, t0 = reference_answer(slides, tr), tr[slides[0]]
        cat2 = {"itc": "micro", "micro": "macro", "macro": "micro"}[t0["category"]]
        # One part of one slide wrong must fail the batch; the example line in the prompt must parse.
        wrong = {q: score_batch(slides, tr, msg)["pass"] for q, msg in (
            ("count", ra.replace(f"{s0}: {t0['count']} ", f"{s0}: {t0['count'] + 1} ")),
            ("mm", ra.replace(f"largest {t0['max_mm']:.3f} mm", f"largest {t0['max_mm'] * 1.2:.3f} mm")),
            ("category", ra.replace(f"mm, {t0['category']},", f"mm, {cat2},")),
            ("area", ra.replace(f"total area {t0['area_mm2']:.4g} mm2", f"total area {t0['area_mm2'] * 1.25:.4g} mm2")),
            ("dropped_line", "\n".join(l for l in ra.splitlines() if not l.startswith(s0))))}
        assert parse_answer(ANSWER)["patient_000_node_0"] == {"count": 12, "mm": 3.10, "category": "macro",
                                                             "area_mm2": 4.52}, parse_answer(ANSWER)
        same = all(fresh[snap][s] == tr[s] for s in slides)
        margins = {s: tr[s]["margin_to_cut"] for s in slides}
        out = {"batch": name, "snapshot": snap, "empty_pass": empty["pass"], "reference_pass": ref["pass"],
               "reference_right": ref["slides_right"], "one_wrong_pass": wrong, "truth_reproduced": same,
               "min_margin_to_cut": min(margins.values()),
               "truth": {s: (tr[s]["count"], tr[s]["max_mm"], tr[s]["category"], tr[s]["area_mm2"]) for s in slides}}
        ok = (not empty["pass"]) and ref["pass"] and ref["slides_right"] == len(slides) and not any(wrong.values()) \
            and same and out["min_margin_to_cut"] >= 0.10
        if not no_open and name != "practice-2":
            want = [s for _, sn, ss in batches if sn == snap for s in ss]
            o = open_check_snap(f"mv-{name}", snap, want)
            o["outlines_on_screen"] = outlines_on_screen(snap, want)
            out["opens"] = o
            ok = ok and o["ok"] and o["outlines_on_screen"]["ok"]
        out["valid"] = ok
        ok_all &= ok
        print(json.dumps(out), flush=True)
    return ok_all


def outlines_on_screen(snap: str, want: list[str]) -> dict:
    """Open the snapshot in a real episode and check what the agent's QuPath shows: the window title
    names a batch slide, and a screenshot of the viewer has the Tumor class color (QuPath's default
    red for Tumor, 200,0,0) on the opened slide's outlines. Saves the screenshot next to the truth file's
    run dir for a human look."""
    ep = "mv-shot"
    run = lambda *a: subprocess.run(["bash", str(ROOT / "apps/lib/episode.sh"), APP, ep, *a], capture_output=True,
                                    text=True, timeout=300)
    run("destroy")
    run("create", "gui", snap)
    try:
        up = run("up")
        time.sleep(4)
        c = f"gb-{APP}-{ep}-browser-1"
        title = subprocess.run(["docker", "exec", c, "xdotool", "search", "--onlyvisible", "--name", "^QuPath",
                                "getwindowname", "%@"], capture_output=True, text=True).stdout.strip()
        png = subprocess.run(["docker", "exec", c, "import", "-window", "root", "png:-"], capture_output=True).stdout
        shots = ROOT / "runs/qupath-validation"
        shots.mkdir(parents=True, exist_ok=True)
        f = shots / f"{snap.removeprefix('qupath@')}.png"
        f.write_bytes(png)
        # Count outline-red pixels in the viewer area with ImageMagick inside the display container.
        hist = subprocess.run(["docker", "exec", c, "sh", "-c",
                               "import -window root png:- | convert png:- -crop 870x700+405+90 "
                               "-fx '(r>0.6&&g<0.15&&b<0.15)?1:0' -format '%[fx:mean*w*h]' info:"],
                              capture_output=True, text=True).stdout.strip()
        red_px = float(hist or 0)
        return {"up": up.returncode == 0, "title": title, "red_px": red_px, "screenshot": str(f),
                "ok": up.returncode == 0 and any(w in title for w in want) and red_px > 50}
    finally:
        run("destroy")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--setting", choices=list(SETTINGS),
                    help="baseline: exams on the original QuPath 0.7.0 (no practice); rec1, rec2, rec3: three "
                         "independent glass box practice agents, each told the job recurs (builds 1 to 3), and exams "
                         "on that agent's build")
    ap.add_argument("--phase", choices=["snapshots", "truth", "validate", "practice", "exam"], required=True)
    ap.add_argument("--which", default="all", help="snapshots: all | practice | exams | exam<N>")
    ap.add_argument("--batch", type=int, choices=[1, 2])
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--round-steps", default="85,85", help="practice action limit per round (8 slides each)")
    ap.add_argument("--exam-steps", type=int, default=175)
    ap.add_argument("--round-cap", type=float, default=6.0)
    ap.add_argument("--exam-cap", type=float, default=3.0)
    ap.add_argument("--max-total-usd", type=float, default=40.0, help="all QuPath case-study spend in the ledger")
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--runs-dir", default=str(ROOT / "runs"))
    ap.add_argument("--dry", action="store_true", help="print the prompts only")
    a = ap.parse_args()
    if a.phase == "snapshots":
        return phase_snapshots(a.which)
    if a.phase == "truth":
        return phase_truth()
    if a.phase == "validate":
        print("ALL VALID" if phase_validate(a.no_open) else "SOME INVALID")
        return
    a.round_steps = [int(x) for x in a.round_steps.split(",")]
    if not a.dry:
        load_keys()
    j = Job(a)
    if a.phase == "practice":
        j.run_practice()
    else:
        j.run_exam(a.batch)


if __name__ == "__main__":
    main()
