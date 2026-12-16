"""QuPath case study: actions and slides right per arm (the numbers on the site).

    python case_studies/qupath/counts.py                       # from case_studies/qupath/data/exams.json
    python case_studies/qupath/counts.py --records RUN_RECORDS  # from the run records' job.json files instead
    python case_studies/qupath/counts.py --records RUN_RECORDS --write   # rebuild case_studies/qupath/data/exams.json

QuPath 0.7.0, lesion-measurement report: 8 held-out slides in 2 exam batches of 4, one exam pass per arm, each
batch done by one fresh black box agent (Claude Opus 5.5, medium effort). Arms: the original QuPath 0.7.0 and the
three practice builds (exams with release notes written from the code diff alone). `steps` is the number of actions
that count toward the limit; `slides_right` counts slides where count, greatest dimension, category and total area
are all right (case_studies/qupath/job.py, score_batch).

Expected output: original 133 actions, builds 64, 43 and 64; 8/8 slides right in every arm.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "case_studies/qupath/data/exams.json"
# arm -> (run folder under <records>/ohif-server/runs, exam keys of batch 1 and 2)
ARMS = {
    "original": ("path-measure-q7_baseline", ["1", "2"]),
    "build 1": ("path-measure-q7m_rec1", ["1dn", "2dn"]),
    "build 2": ("path-measure-q7m_rec2", ["1dn", "2dn"]),
    "build 3": ("path-measure-q7m_rec3", ["1dn", "2dn"]),
}
KEEP = ("batch", "model", "status", "steps", "cost_usd", "slides", "slides_right", "per_slide", "prompt",
        "final_message")


def from_records(records: Path) -> dict:
    out = {}
    for arm, (run, keys) in ARMS.items():
        exams = json.loads((records / "ohif-server/runs" / run / "job.json").read_text())["exams"]
        out[arm] = {"run": run, "exams": {k: {f: exams[k][f] for f in KEEP} for k in keys}}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", type=Path, help="run-records folder (default: read the data file)")
    ap.add_argument("--write", action="store_true", help="write the data file from --records")
    a = ap.parse_args()
    arms = from_records(a.records) if a.records else json.loads(DATA.read_text())
    if a.write:
        DATA.parent.mkdir(parents=True, exist_ok=True)
        DATA.write_text(json.dumps(arms, indent=1, ensure_ascii=False) + "\n")
    print("QuPath 0.7.0 lesion-measurement report (8 held-out slides, 2 batches of 4)")
    for arm, d in arms.items():
        ex = d["exams"]
        assert all(e["status"] == "done" for e in ex.values()), arm
        per = ", ".join(f"batch {e['batch']}: {e['steps']}" for e in ex.values())
        print(f"  {arm:9s} {sum(e['steps'] for e in ex.values())} actions ({per}), "
              f"{sum(e['slides_right'] for e in ex.values())}/8 slides right")


if __name__ == "__main__":
    main()
