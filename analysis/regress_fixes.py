"""Run a bug task's regression test on the original app, the reference fix, or an agent's patched app. No model calls.

    uv run python analysis/regress_fixes.py JOBS.tsv OUT.json [WORKERS]

JOBS.tsv columns: label, task, regression (a test name: <task> for tasks/<task>/regression.py, <task>-<extra> for
tasks/<task>/regression_<extra>.py), diff (path to a final.diff; "-" = no change, i.e. the original app;
"reference" = the task's reference fix, tasks/<task>/reference_fix.diff).
Each job starts a fresh copy of the app with that diff applied (eval/preserve.run_preservation, in its own folder
runs/regression/<label>/ holding only a copy of the diff) and runs the given test. The task's other
preservation checks are left out. Results are appended to OUT.json. data/bug-fix-regression-tests.tsv holds
the results the post uses.
"""
import csv
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.preserve import run_preservation  # noqa: E402
from tasks.schema import load_spec, regression_path, spec_path  # noqa: E402

if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"):
    sys.exit(__doc__)
jobs_file, out_file = Path(sys.argv[1]), Path(sys.argv[2])
workers = int(sys.argv[3]) if len(sys.argv) > 3 else 2
BASE = ROOT / "runs/regression"


def one(job):
    label, task, reg, diff = job["label"], job["task"], job["regression"], job["diff"]
    d = BASE / label
    d.mkdir(parents=True, exist_ok=True)
    spec = load_spec(spec_path(task, ROOT))
    src = ROOT / spec.reference_fix if diff == "reference" else (None if diff == "-" else Path(diff))
    if src is not None:
        shutil.copy(src, d / "final.diff")
    elif (d / "final.diff").exists():
        (d / "final.diff").unlink()
    spec = spec.model_copy(update={"reference_regression": regression_path(task, reg), "preservation": []})
    try:
        out = run_preservation(d, spec)
        rr = out.get("reference_regression")
        res = {"passed": bool(rr and rr["passed"]), "detail": (rr or {}).get("detail", ""),
               "start_error": out.get("start_error", "")[-300:]}
    except Exception as e:  # noqa: BLE001 - recorded, the batch goes on
        res = {"passed": False, "detail": f"runner error: {e!r}"[:400]}
    res.update(label=label, task=task, regression=reg, diff=diff)
    print(json.dumps(res), flush=True)
    return res


jobs = list(csv.DictReader(open(jobs_file), delimiter="\t"))
with ThreadPoolExecutor(workers) as ex:
    results = list(ex.map(one, jobs))
prev = json.loads(out_file.read_text()) if out_file.exists() else []
out_file.write_text(json.dumps(prev + results, indent=1))
print("DONE", sum(r["passed"] for r in results), "of", len(results), "passed")
