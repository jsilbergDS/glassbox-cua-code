"""HealthAdminBench case study: benchmark points, actions and the EMR-only build's Save-note figures (the site's numbers).

    python case_studies/healthadmin/counts.py               # from case_studies/healthadmin/data/
    python case_studies/healthadmin/counts.py --records RUN_RECORDS --tasks TASKS_DIR --write
                                                            # rebuild the two data files from the run records

52 held-out prior authorization tasks, one exam run per task per arm, each by a fresh black box agent (GPT 6.1 Sol,
medium effort) with the benchmark's zero-shot prompt plus one line saying where the payer-portal logins are, and the
benchmark's own turn limits (40/120/200 by difficulty). Scored by HealthAdminBench's unmodified evaluator.
Arms (field `arm`): `stock` (original apps), `open4-nonotes` (the build that may change all four apps, with the
"Import referral into draft" button) and `clinic-nonotes` (the build that may change only the EMR). No arm is given
release notes.

Data files:
  exams.jsonl   one row per exam run: arm, task, status, actions, turns, benchmark {score, max_points, passed},
                prompt, final message (a copy of the run's results.jsonl).
  checks.jsonl  one row per exam run: each benchmark check (query, description, points earned and possible), and
                whether the run's final EMR record holds an authorization-determination note and the note the EMR-only
                build's authorization-panel Save writes (subject "Payer reference recorded").

Expected output: stock 555/756 points, 3,799 actions; open4-nonotes 602/756, 2,445 actions; clinic-nonotes 514/756,
3,198 actions. EMR-only build: Save used on 35 of 52 tasks; 30 points lost on the benchmark's addedAuthNote check in
runs whose record holds the Save's note.
"""
import argparse
import collections
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "case_studies/healthadmin/data"
RUN = "glassbox-openemr/runs/hab-cred-hint"  # the exam run, under the run records
SAVE_SUBJECT = "Payer reference recorded"     # written by the EMR-only build's authorization-panel Save
AUTH_FLAG = "full_state.agentActions.addedAuthNote"  # set only by the original EMR's "Add Note" form
ARMS = {"stock": "original apps", "open4-nonotes": "glass box build, all apps",
        "clinic-nonotes": "glass box build, EMR only"}


def notes_in_record(emr: dict) -> dict:
    found = {"auth_determination_note": False, "save_note": False}

    def walk(x):
        if isinstance(x, dict):
            if "subject" in x and x.get("category") == "auth_determination":
                found["auth_determination_note"] = True
            if x.get("subject") == SAVE_SUBJECT:
                found["save_note"] = True
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(emr)
    return found


def build_data(records: Path, tasks: Path) -> None:
    run = records / RUN
    rows = [json.loads(l) for l in (run / "results.jsonl").read_text().splitlines() if l.strip()]
    checks = []
    for r in rows:
        ep = run / Path(r["dir"]).relative_to("runs/hab-cred-hint")
        score = json.loads((ep / "hab_score.json").read_text())
        evals = json.loads((tasks / f"{r['task']}.json").read_text())["evals"]
        assert len(evals) == len(score["evals"]), r["task"]
        st = json.loads((ep / "portals_state.json").read_text())
        st = st.get("portals_state", st)
        checks.append({"arm": r["arm"], "task": r["task"], **notes_in_record(st["emr"]),
                       "checks": [{"query": e.get("query"), "description": s["description"], "points": s["points"],
                                   "max_points": e.get("points", 1)} for e, s in zip(evals, score["evals"])]})
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "exams.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (DATA / "checks.jsonl").write_text("".join(json.dumps(c) + "\n" for c in checks))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", type=Path, help="run-records folder (with --write)")
    ap.add_argument("--tasks", type=Path, help="the benchmark's v3 prior_auth task folder (with --write)")
    ap.add_argument("--write", action="store_true", help="rebuild the data files from --records and --tasks")
    ap.add_argument("--per-task", action="store_true", help="also print each task's points and actions per arm")
    a = ap.parse_args()
    if a.write:
        build_data(a.records, a.tasks)
    rows = [json.loads(l) for l in (DATA / "exams.jsonl").read_text().splitlines()]
    arms = collections.defaultdict(collections.Counter)
    for r in rows:
        x = arms[r["arm"]]
        x["tasks"] += 1
        x["points"] += r["benchmark"]["score"]
        x["max_points"] += r["benchmark"]["max_points"]
        x["full_passes"] += bool(r["benchmark"]["passed"])
        x["actions"] += r["actions"]
        x["status " + r["status"]] += 1
    for arm, label in ARMS.items():
        x = arms[arm]
        print(f"{arm} ({label}): {x['tasks']} tasks, {x['points']:.0f}/{x['max_points']:.0f} points "
              f"({100 * x['points'] / x['max_points']:.1f}%), {x['full_passes']} full passes, {x['actions']} actions, "
              + ", ".join(f"{k} {v}" for k, v in sorted(x.items()) if k.startswith("status")))
    s = arms["stock"]["actions"]
    for arm in ("open4-nonotes", "clinic-nonotes"):
        print(f"{arm} vs stock: {100 * (s - arms[arm]['actions']) / s:.1f}% fewer actions, "
              f"{arms[arm]['points'] - arms['stock']['points']:+.0f} points")
    by = {(r["arm"], r["task"]): r for r in rows}
    tasks = sorted({r["task"] for r in rows}, key=lambda t: (["easy", "medium", "hard"].index(t.split("-")[1]),
                                                             int(t.split("-")[2])))
    print("by difficulty (points/max, actions):")
    for d in ("easy", "medium", "hard"):
        ts = [t for t in tasks if t.split("-")[1] == d]
        print(f"  {d} ({len(ts)} tasks): " + "; ".join(
            f"{arm} {sum(by[arm, t]['benchmark']['score'] for t in ts):.0f}/"
            f"{sum(by[arm, t]['benchmark']['max_points'] for t in ts):.0f}, "
            f"{sum(by[arm, t]['actions'] for t in ts)}" for arm in ARMS))
    for arm in ("open4-nonotes", "clinic-nonotes"):
        c = collections.Counter("higher" if by[arm, t]["benchmark"]["score"] > by["stock", t]["benchmark"]["score"]
                                else "lower" if by[arm, t]["benchmark"]["score"] < by["stock", t]["benchmark"]["score"]
                                else "tied" for t in tasks)
        print(f"{arm} vs stock, per task: higher on {c['higher']}, tied on {c['tied']}, lower on {c['lower']}")
    if a.per_task:
        print("task: points/max and actions per arm (" + ", ".join(ARMS) + ")")
        for t in tasks:
            print(f"  {t}: " + "  ".join(f"{by[arm, t]['benchmark']['score']:.0f}/{by[arm, t]['benchmark']['max_points']:.0f}"
                                        f" {by[arm, t]['actions']}" for arm in ARMS))

    checks = [json.loads(l) for l in (DATA / "checks.jsonl").read_text().splitlines()]
    clinic = [c for c in checks if c["arm"] == "clinic-nonotes"]
    used = sorted(c["task"] for c in clinic if c["save_note"])
    lost = {c["task"]: sum(k["max_points"] - k["points"] for k in c["checks"] if k["query"] == AUTH_FLAG)
            for c in clinic if c["save_note"]}
    lost = {t: v for t, v in lost.items() if v}
    print(f"EMR-only build: Save note in the final record on {len(used)} of {len(clinic)} tasks")
    print(f"EMR-only build: {sum(lost.values()):.0f} points lost on the addedAuthNote check in runs whose record holds the Save note")
    print("  tasks:", " ".join(sorted(lost)))


if __name__ == "__main__":
    main()
