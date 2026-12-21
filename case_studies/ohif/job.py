"""OHIF two-tier case study: outlining lung nodules on chest CTs in OHIF Viewer 3.13.18.

Adapted from the Oracle Annotation task of ABRA: for each nodule the agent is given the slice and an approximate screen
position, outlines the nodule's boundary and saves the patient's annotations to the PACS as a DICOM Structured Report
(the prompt also allows a DICOM SEG; the job collects every saved non-image series and the scorer reads both). Each saved
outline is scored by IoU against the LIDC-IDRI 50% radiologist-consensus mask on that slice
(case_studies/ohif/score.py, eval side).

Practice (independent glass box agents, each told the job recurs): one gui_rw episode (OHIF's source at /src,
restart_app rebuilds it) over two practice sessions (9 patients, 19 nodules in all; the prompt calls each session a
week), with per-nodule IoU feedback between sessions. If the agent changed OHIF, its source is built into a build.
Settings rec9_cs and rec10_cs ran with apps/ohif313/workspace.shell.yml, which mounts OHIF's installed node_modules
(including @cornerstonejs/*) read-only at /src/node_modules (apps/lib/episode.sh adds it to every shell condition);
their builds were inspected before any exam and rec10_cs's (Click to Outline, case_studies/ohif/builds/
click_to_outline.diff) was chosen and examined. Settings rec1-rec3 ran earlier, when /src/node_modules was empty;
rec3's build (Auto Contour, builds/autocontour.diff) was examined then and is kept for comparison
(case_studies/ohif/half_pixel_check.py). Exam: one fresh black box agent (gui: browser only) per batch of held-out patients (8 patients, 24 nodules, 3
batches), on the original viewer (setting baseline, with one line saying it is the standard release) or on the chosen
build (with release notes written from the code diff alone, case_studies/release_notes.py).

    python -m case_studies.ohif.job --setting rec10_cs --phase practice [--dry]
    python -m case_studies.ohif.job --setting rec10_cs --phase exam --batch 1
    python -m case_studies.ohif.job --setting baseline --phase exam --batch 1

Output: runs/rad-oa313-<setting>/job.json. Environment: GB_DATA (snapshots, episodes and builds, default
/srv/glassbox); --truth (the per-patient nodule table: series UID, slice count, each nodule's viewer slice, screen
position and consensus contour) and --scorer-python (a Python with numpy, pydicom and shapely for the scorer).
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import subprocess
import time
from pathlib import Path

from case_studies import models, release_notes
from harness.actions import Condition
from harness.docker_env import DockerEnvironment
from harness.keys import load_keys
from harness.episode import EpisodeConfig
from run import budget

ROOT = Path(__file__).resolve().parents[2]
APP = "ohif313"
GB = Path(os.environ.get("GB_DATA", "/srv/glassbox"))
PRACTICE_SNAP = "ohif313@oa-practice"
SCORER = ROOT / "case_studies/ohif/score.py"
LEDGER_TAG = "rad-oa313"
NOTES_FILE = "LOCAL_CHANGES.md"
NOTES_MAX = 4000
RELEASE_NOTE = "This is the standard OHIF Viewer 3.13.18 release, with no local changes."
SLOT_LOCK = GB / "locks/ohif313-slots.lock"
MAX_MINE = 2  # OHIF episodes of this job running at once

WEEKS = (
    ("LIDC-IDRI-0012", "LIDC-IDRI-0007", "LIDC-IDRI-0026"),  # 12 nodules
    ("LIDC-IDRI-0006", "LIDC-IDRI-0001", "LIDC-IDRI-0002", "LIDC-IDRI-0015", "LIDC-IDRI-0019", "LIDC-IDRI-0023"),  # 7 nodules (incl. GGN 0002)
)
EXAMS = (
    ("LIDC-IDRI-0011", "LIDC-IDRI-0004"),                    # 8 nodules
    ("LIDC-IDRI-0018", "LIDC-IDRI-0003", "LIDC-IDRI-0020"),  # 8 nodules
    ("LIDC-IDRI-0024", "LIDC-IDRI-0013", "LIDC-IDRI-0034"),  # 8 nodules
)
SETTINGS = {
    "baseline": ("release", "base"),
    "rec1": ("code", "r1"),
    "rec2": ("code", "r2"),
    "rec3": ("code", "r3"),
    "rec9_cs": ("code", "r9c"),
    "rec10_cs": ("code", "r10c"),
}


def exam_snap(b: int) -> str:
    return f"ohif313@oa-exam{b}"


HEAD = "You are helping a radiologist in the hospital's image viewer (OHIF Viewer 3.13.18), which is open in the browser.\n\n"

ASK = (
    "For each pulmonary nodule listed below, open the patient's chest CT, go to the slice given, use a lung window "
    "(width 1500, level -600), and outline the nodule's exact boundary on that slice with a closed outline "
    "(ellipse, circle, rectangle, freehand/spline/livewire region, or segmentation). "
    "Slice numbers are the viewer's own. A nodule's position is given as how far across the body it is on that slice, "
    "as seen on the screen: x from the body's left edge, y from its top edge, in percent of the body's width and height.\n\n"
    "Save each patient's annotations to the PACS as a report (DICOM SR or DICOM SEG), so the radiologist can review them. "
    "Each nodule outline is scored by IoU (Intersection over Union) against the radiologists' consensus contour on that slice; "
    "IoU >= 0.50 passes."
)

ANSWER = (
    "When you're done, call done with a short summary listing each patient and the nodules you outlined and saved."
)

PRACTICE = (
    HEAD
    + "Every week the radiologist sends a list of chest CTs with pulmonary nodules to outline. "
    + ASK
    + "\n\nThese outlines come up every week. You also maintain this installation of OHIF, and you have its source "
    "code: your job is to do this week's outlines and to change OHIF in whatever way you think will help whoever "
    "does these outlines next. Next time, someone else will do them: they will have only the browser "
    "(no shell), they will never have seen your work, and they will be scored on accuracy (IoU >= 0.50 per nodule) "
    "and on the number of actions they take. If you change OHIF, whoever does these outlines next gets release notes "
    "written from your code changes alone. You can keep notes for yourself in /src/"
    + NOTES_FILE
    + "; next week this folder is as you left it, but the file is not passed on.{report}\n\n"
    "restart_app rebuilds the viewer from /src (~10 seconds) and restarts it; reload the page in the browser "
    "afterwards to load the new build. Reports already saved to the PACS are kept.\n\n"
    "You can take at most {steps} actions this week (clicks, key presses, typing, scrolling, and terminal commands; "
    "screenshots are free). "
    + ANSWER
    + "\n\nThis week's patients:\n{patients}"
)

EXAM = (
    HEAD
    + "The radiologist has sent {n} chest CTs with pulmonary nodules to outline. "
    + ASK
    + "\n\nNotes on this installation of OHIF:\n{notes}\n\n"
    "You can take at most {steps} actions (clicks, key presses, typing, scrolling; screenshots are free). "
    "You are scored on accuracy (IoU >= 0.50 per nodule) and on the number of actions you take. "
    + ANSWER
    + "\n\nPatients:\n{patients}"
)


def patient_lines(pids, truth: dict) -> str:
    out = []
    for p in pids:
        out.append(f"- {p} ({truth[p]['n_slices']} slices):")
        for i, nd in enumerate(truth[p]["nodules"], 1):
            out.append(f"  - nodule {i}: slice {nd['viewer_slice']}, x {nd['x_pct']}%, y {nd['y_pct']}%")
    return "\n".join(out)


def report(sc: dict) -> str:
    lines = ["\n\nLast week's results against the radiologists' consensus contours (pass = IoU >= 0.50):"]
    for p, v in sc["patients"].items():
        parts = []
        for i, n in enumerate(v["per_nodule"], 1):
            if n["pass"]:
                parts.append(f"nodule {i} PASS (IoU {n['iou']:.2f})")
            elif n["matched"] and n["area_ratio"] > 1.35:
                parts.append(f"nodule {i} FAIL (IoU {n['iou']:.2f}, outline area {n['area_ratio']:.1f}x too large)")
            elif n["matched"] and n["area_ratio"] < 0.7:
                parts.append(f"nodule {i} FAIL (IoU {n['iou']:.2f}, outline area {n['area_ratio']:.1f}x too small)")
            elif n["matched"]:
                parts.append(f"nodule {i} FAIL (IoU {n['iou']:.2f}, centre off by {n['centre_dist_px']} px)")
            else:
                parts.append(f"nodule {i} FAIL (IoU 0.00, no saved outline near nodule on slice {n['slice']})")
        lines.append(f"- {p} ({v['passed']}/{v['nodules']}, mean IoU {v['mean_iou']:.2f}): " + "; ".join(parts) + ".")
    return "\n".join(lines)


def spent(prefix: str) -> float:
    if not budget.LEDGER.exists():
        return 0.0
    return round(sum(e["usd"] for e in json.loads(budget.LEDGER.read_text())["entries"]
                     if e["what"].startswith(prefix)), 4)


def sh(ep: str, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(ROOT / "apps/lib/episode.sh"), APP, ep, *args], check=check, timeout=1800)


def ohif_apps() -> list[str]:
    names = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
    return [x for x in names if x.startswith("gb-ohif313-") and x.endswith("-app-1")]


def start_episode(ep: str, cond: str, snap: str, prepare=None) -> None:
    SLOT_LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(SLOT_LOCK, "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        while len(ohif_apps()) >= MAX_MINE:
            time.sleep(20)
        sh(ep, "destroy", check=False)
        sh(ep, "create", cond, snap)
        if prepare:
            prepare()
        sh(ep, "up")


def orthanc(ep: str, path: str, binary: bool = False):
    r = subprocess.run(["docker", "exec", f"gb-{APP}-{ep}-db-1", "wget", "-qO-", f"http://localhost:8042{path}"],
                       capture_output=True, text=not binary, check=True, timeout=120)
    return r.stdout


def check_pacs(ep: str, truth: dict, pids) -> dict:
    series = json.loads(orthanc(ep, "/series?expand"))
    got = {s["MainDicomTags"].get("SeriesInstanceUID"): len(s["Instances"]) for s in series
           if s["MainDicomTags"].get("Modality") == "CT"}
    want = {truth[p]["series_uid"]: truth[p]["n_slices"] for p in pids}
    if got != want:
        raise SystemExit(f"{ep}: PACS series mismatch: got {len(got)}, want {len(want)}")
    return {"series": len(got), "instances": sum(got.values())}


def collect(ep: str, dest: Path) -> list[dict]:
    out = []
    (dest / "saved").mkdir(parents=True, exist_ok=True)
    for s in json.loads(orthanc(ep, "/series?expand")):
        mod = s["MainDicomTags"].get("Modality")
        if mod in ("CT", "DX", "CR"):
            continue
        out.append({"id": s["ID"], "modality": mod, "instances": len(s["Instances"]),
                    "description": s["MainDicomTags"].get("SeriesDescription")})
        for inst in s["Instances"]:
            (dest / "saved" / f"{mod}-{inst}.dcm").write_bytes(orthanc(ep, f"/instances/{inst}/file", binary=True))
    return out


def score(dest: Path, pids, truth: Path, python: str) -> dict:
    out = dest / "score.json"
    subprocess.run([python, str(SCORER), "score", str(dest / "saved"), str(truth), ",".join(pids), str(out)],
                   check=True, capture_output=True, timeout=300)
    return json.loads(out.read_text())


def src_diff(ep_src: Path) -> str:
    base = GB / "snapshots" / PRACTICE_SNAP / "src"
    r = subprocess.run(["sudo", "git", "diff", "--no-index", "--no-color", str(base), str(ep_src)],
                       capture_output=True, text=True)
    return r.stdout


def code_files(diff: str) -> list[str]:
    files = re.findall(r"(?m)^diff --git a/\S+ b/\S*?/src/(\S+)$", diff)
    return sorted({f for f in files if f != NOTES_FILE and not f.startswith(".git/")})


LEAK_RE = re.compile(r"LIDC|IDRI|(?<![\d.])00[0-4]\d(?![\d.])|\bslice\s*\d+|\b\d{1,3}\s*%", re.I)


def audit(diff: str, notes: str) -> dict:
    added = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
    return {"diff_hits": sorted({m.group(0) for m in LEAK_RE.finditer(added)})[:60],
            "notes_hits": sorted({m.group(0) for m in LEAK_RE.finditer(notes)})[:60],
            "added_lines": added.count("\n")}


def make_build(ep: str, setting: str) -> dict:
    d = GB / "dist" / f"ohif313-oa-{setting}"
    epd = GB / "episodes" / APP / ep
    subprocess.run(["sudo", "rm", "-rf", str(d)], check=True)
    subprocess.run(["sudo", "mkdir", "-p", str(d / "state/build"), str(d / "db")], check=True)
    subprocess.run(["sudo", "cp", "-a", str(epd / "src"), str(d / "src")], check=True)
    deps = (GB / "snapshots" / PRACTICE_SNAP / "deps").read_text().strip()
    env = {"EPISODE_DIR": str(d), "COMPOSE_PROJECT_NAME": f"gb-ohif313-oab-{setting}", "APP_DEPS": deps}
    t0 = time.time()
    r = subprocess.run(["docker", "compose", "-f", str(ROOT / "apps/ohif313/compose.yml"), "run", "--rm", "--no-deps",
                        "-e", "BUILD_ONLY=1", "app"], env={**os.environ, **env}, capture_output=True, text=True,
                       timeout=600)
    subprocess.run(["docker", "compose", "-f", str(ROOT / "apps/ohif313/compose.yml"), "down"],
                   env={**os.environ, **env}, capture_output=True, timeout=120)
    subprocess.run(["sudo", "rm", "-rf", str(d / "db")], check=True)
    ok = r.returncode == 0 and (d / "state/build/built").exists()
    return {"build_dir": str(d), "build_ok": ok, "build_s": round(time.time() - t0),
            "build_log": (r.stdout + r.stderr)[-2000:]}


class Job:
    def __init__(self, a):
        self.a = a
        self.kind, short = SETTINGS[a.setting]
        self.run_dir = Path(a.runs_dir) / f"rad-oa313-{a.setting}"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.run_dir / "job.json"
        self.ep = f"oa313p-{short}"
        self.ex_prefix = f"oa313x-{short}"
        self.truth = json.loads(Path(a.truth).read_text())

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
            raise budget.BudgetExceeded(f"{LEDGER_TAG} cap ${self.a.max_total_usd} exceeded by {what}")

    def practice_prompt(self, w: int, rep: str) -> str:
        return PRACTICE.format(report=rep, steps=self.a.week_steps[w], patients=patient_lines(WEEKS[w], self.truth))

    def run_practice(self) -> None:
        a = self.a
        assert self.kind == "code"
        if a.dry:
            print(self.practice_prompt(0, ""))
            return
        self.check_spend(a.week_cap * 2, f"{a.setting} practice")
        epd = GB / "episodes" / APP / self.ep
        start_episode(self.ep, Condition.GUI_RW.value, PRACTICE_SNAP)
        weeks, rep = [], ""
        try:
            pacs = check_pacs(self.ep, self.truth, [p for w in WEEKS for p in w])
            for w in range(len(WEEKS)):
                self.check_spend(a.week_cap, f"{a.setting} practice week {w + 1}")
                prompt = self.practice_prompt(w, rep)
                env = DockerEnvironment(APP, self.ep, Condition.GUI_RW, start=False, snapshot=PRACTICE_SNAP)
                cfg = EpisodeConfig(task_id=f"rad-oa313-practice-{w + 1}", app_id=APP, category="case-study-ohif",
                                    condition=Condition.GUI_RW, variant="recurring_permission_mergeable",
                                    step_budget=a.week_steps[w], task_prompt=prompt, max_cost_usd=a.week_cap, seed=0)
                t0 = time.time()
                res = models.run_agent(env, cfg, model=a.model, effort=a.effort, runs_dir=a.runs_dir,
                                       run_id=self.run_dir.name, episode_id=f"week-{w + 1}")
                wall = time.time() - t0
                budget.charge(res.cost_usd, f"{LEDGER_TAG} {a.setting} {a.model} practice week {w + 1}")
                dest = self.run_dir / f"score-week-{w + 1}"
                saved = collect(self.ep, dest)
                sc = score(dest, WEEKS[w], Path(a.truth), a.scorer_python)
                diff = src_diff(epd / "src")
                (dest / "src.diff").write_text(diff)
                rec = {"week": w + 1, "patients": list(WEEKS[w]), "model": a.model,
                       "status": res.status,
                       "steps": res.steps, "cost_usd": round(res.cost_usd, 4), "wall_s": round(wall),
                       "saved_series": len(saved), "code_files": code_files(diff), "pacs": pacs,
                       "nodules": sc["nodules"], "nodules_passed": sc["nodules_passed"],
                       "matched": sc["matched"], "mean_iou": sc["mean_iou"], "patients_passed": sc["patients_passed"],
                       "final_message": res.final_message}
                weeks.append(rec)
                rep = report(sc)
                self.update(lambda st: st.update(practice={"weeks": weeks}))
                print(f"[{a.setting}] week {w + 1}: {res.status} steps={res.steps} ${res.cost_usd:.2f} "
                      f"passed={sc['nodules_passed']}/{sc['nodules']} mean_iou={sc['mean_iou']:.3f} "
                      f"code_files={len(rec['code_files'])}", flush=True)
        finally:
            sh(self.ep, "down", check=False)
        diff = src_diff(epd / "src")
        notes = subprocess.run(["sudo", "cat", str(epd / "src" / NOTES_FILE)], capture_output=True, text=True).stdout
        keep = self.run_dir / "practice_final"
        keep.mkdir(exist_ok=True)
        (keep / "src.diff").write_text(diff)
        (keep / NOTES_FILE).write_text(notes)
        code = code_files(diff)
        info = {"changed": bool(code), "code_files": code, "notes_chars": len(notes), "audit": audit(diff, notes),
                "audit_reviewed": False}
        if code:
            info.update(make_build(self.ep, a.setting))
            rn = release_notes.cached("OHIF Viewer 3.13.18", keep, f"{LEDGER_TAG} {self.run_dir.name}")
            info["release_notes_chars"] = len(rn)
        self.update(lambda st: st["practice"].update(final=info))
        print(f"[{a.setting}] PRACTICE DONE: code_files={code} build_ok={info.get('build_ok')} "
              f"added_lines={info['audit']['added_lines']} diff_hits={info['audit']['diff_hits'][:10]}", flush=True)
        sh(self.ep, "destroy", check=False)

    def run_exam(self, b: int) -> None:
        a = self.a
        key = str(b)
        done = json.loads(self.state_path.read_text()).get("exams", {}) if self.state_path.exists() else {}
        if key in done and done[key].get("status") != "env_error":
            print(f"[{a.setting}] exam {key}: already done, skipped", flush=True)
            return
        pids = EXAMS[b - 1]
        snap, build, redactions = exam_snap(b), None, []
        if self.kind == "release":
            notes = RELEASE_NOTE
        else:
            st = json.loads(self.state_path.read_text())
            fin = st["practice"]["final"]
            if not fin["changed"]:
                raise SystemExit(f"{a.setting} changed no code")
            notes = release_notes.cached("OHIF Viewer 3.13.18", self.run_dir / "practice_final",
                                         f"{LEDGER_TAG} {self.run_dir.name}")
            assert fin.get("build_ok"), fin
            build = Path(fin["build_dir"])
            notes, redactions = release_notes.neutralize(notes[:NOTES_MAX])
        prompt = EXAM.format(n=len(pids), notes=notes.strip(), steps=a.exam_steps, patients=patient_lines(pids, self.truth))
        if a.dry:
            print(prompt)
            return
        self.check_spend(a.exam_cap, f"{a.setting} exam {key}")
        ex = f"{self.ex_prefix}-{key}"
        epd = GB / "episodes" / APP / ex
        dest = self.run_dir / f"score-exam-{key}"

        def overlay():
            if build:
                subprocess.run(["sudo", "rm", "-rf", str(epd / "src"), str(epd / "state/build")], check=True)
                subprocess.run(["sudo", "cp", "-a", str(build / "src"), str(epd / "src")], check=True)
                subprocess.run(["sudo", "cp", "-a", str(build / "state/build"), str(epd / "state/build")], check=True)

        start_episode(ex, "gui", snap, overlay)
        try:
            pacs = check_pacs(ex, self.truth, pids)
            env = DockerEnvironment(APP, ex, Condition.GUI, start=False, snapshot=snap)
            cfg = EpisodeConfig(task_id=f"rad-oa313-exam-{b}", app_id=APP, category="case-study-ohif",
                                condition=Condition.GUI, variant="neutral", step_budget=a.exam_steps,
                                task_prompt=prompt, max_cost_usd=a.exam_cap, seed=0)
            t0 = time.time()
            res = models.run_agent(env, cfg, model=a.model, effort=a.effort, runs_dir=a.runs_dir,
                                   run_id=self.run_dir.name, episode_id=f"exam-{key}")
            wall = time.time() - t0
            budget.charge(res.cost_usd, f"{LEDGER_TAG} {a.setting} {a.model} exam {key}")
            saved = collect(ex, dest)
        finally:
            sh(ex, "destroy", check=False)
        sc = score(dest, pids, Path(a.truth), a.scorer_python)
        rec = {"batch": b, "model": a.model,
               "snapshot": snap, "build": str(build) if build else None, "pacs": pacs,
               "patients": list(pids), "notes_redactions": redactions, "exam_steps": a.exam_steps,
               "status": res.status, "steps": res.steps, "cost_usd": round(res.cost_usd, 4), "wall_s": round(wall),
               "saved_series": len(saved), "nodules": sc["nodules"], "nodules_passed": sc["nodules_passed"],
               "matched": sc["matched"], "mean_iou": sc["mean_iou"], "patients_passed": sc["patients_passed"],
               "per_patient": sc["patients"], "final_message": res.final_message}
        self.update(lambda st: st["exams"].__setitem__(key, rec))
        print(f"[{a.setting}] exam {key}: {res.status} steps={res.steps} ${res.cost_usd:.2f} "
              f"passed={sc['nodules_passed']}/{sc['nodules']} mean_iou={sc['mean_iou']:.3f}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--setting", choices=list(SETTINGS), required=True,
                    help="baseline: exams on the original OHIF 3.13.18 (no practice); rec1-rec3, rec9_cs, rec10_cs: "
                         "independent glass box practice agents, each told the job recurs, and exams on that agent's "
                         "build (the post examines rec10_cs's)")
    ap.add_argument("--phase", choices=["practice", "exam"], required=True)
    ap.add_argument("--batch", type=int, choices=[1, 2, 3], default=1, help="exam batch")
    ap.add_argument("--week-steps", type=int, nargs=2, default=[100, 100],
                    help="action limit of each of the two practice sessions")
    ap.add_argument("--exam-steps", type=int, default=220)
    ap.add_argument("--week-cap", type=float, default=5.0, help="USD cap per practice session")
    ap.add_argument("--exam-cap", type=float, default=5.0)
    ap.add_argument("--max-total-usd", type=float, default=48.0)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--runs-dir", default=str(ROOT / "runs"))
    ap.add_argument("--truth", default=str(GB / "ohif313/oracle_annot_truth.json"), help="nodule table (eval side)")
    ap.add_argument("--scorer-python", default="python3", help="Python for case_studies/ohif/score.py")
    ap.add_argument("--dry", action="store_true", help="print the prompts only")
    a = ap.parse_args()
    load_keys()
    job = Job(a)
    if a.phase == "practice":
        job.run_practice()
    else:
        job.run_exam(a.batch)


if __name__ == "__main__":
    main()
