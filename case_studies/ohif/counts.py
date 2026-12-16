"""OHIF case study: contour IoU and actions per arm (the numbers on the site).

    python case_studies/ohif/counts.py                        # from case_studies/ohif/data/exams.json
    python case_studies/ohif/counts.py --records RUN_RECORDS   # from the run records' job.json files instead
    python case_studies/ohif/counts.py --records RUN_RECORDS --write   # rebuild case_studies/ohif/data/exams.json

OHIF Viewer 3.13.18, nodule outlining: 8 held-out patients (24 nodules) in 3 exam batches, one exam pass per arm, each
batch done by one fresh black box agent (Claude Opus 5.5, medium effort). Arms: the original viewer and the selected
practice build (Auto Contour; exams with release notes written from the code diff alone). Each nodule's IoU is
against the LIDC-IDRI 50% consensus mask on its slice (case_studies/ohif/score.py); a nodule with no
saved outline counts as IoU 0.

Expected output: original 323 actions, mean IoU 0.666; build 220 actions, mean IoU 0.792 (31.9% fewer actions).
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "case_studies/ohif/data/exams.json"
# arm -> (run folder under <records>/ohif-server/runs, exam keys of batch 1, 2 and 3)
ARMS = {"original": ("rad-oa313-baseline", ["1", "2", "3"]), "build": ("rad-oa313-rec3", ["1dn", "2dn", "3dn"])}
KEEP = ("batch", "model", "status", "steps", "cost_usd", "patients", "nodules", "nodules_passed", "mean_iou",
        "per_patient", "final_message")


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
    ious, steps = {}, {}
    for arm, d in arms.items():
        per = {}
        for e in d["exams"].values():
            assert e["status"] == "done", arm
            for pid, p in e["per_patient"].items():
                for n in p["per_nodule"]:
                    per[(pid, n["nodule"])] = n["iou"] or 0.0
        ious[arm], steps[arm] = per, sum(e["steps"] for e in d["exams"].values())
        vals = list(per.values())
        batches = ", ".join(f"batch {e['batch']}: {e['steps']}" for e in d["exams"].values())
        print(f"{arm}: {steps[arm]} actions ({batches}), {len(vals)} nodules, mean IoU {sum(vals) / len(vals):.3f}, "
              f"IoU >= 0.70 on {sum(v >= 0.70 for v in vals)}, >= 0.80 on {sum(v >= 0.80 for v in vals)}")
    o, b = ious["original"], ious["build"]
    print(f"build higher on {sum(b[k] > o[k] for k in o)} of {len(o)} nodules")
    print(f"build vs original: {100 * (steps['original'] - steps['build']) / steps['original']:.1f}% fewer actions")
    print("per nodule (patient, nodule: original IoU -> build IoU):")
    for k in sorted(o):
        print(f"  {k[0]} {k[1]}: {o[k]:.3f} -> {b[k]:.3f}")


if __name__ == "__main__":
    main()
