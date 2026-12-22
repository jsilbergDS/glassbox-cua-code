"""Check data/ against the raw run records.

    uv run python analysis/check_episodes.py RUN_RECORDS

RUN_RECORDS holds the run records as <host>/runs/<run>/: each run folder has a file of scored rows, one per
episode, written by run/run_tasks.py (named paper1.jsonl in the archived runs and episodes.jsonl in new ones),
and one folder per episode with final.diff, checker.json, preservation.json and the trajectory. Checks:
1. every row of data/episodes.json matches its scored row (status, steps, task checker, lasting change);
2. the runs counted as throwaway tools because their final diff is only blank lines (BLANK_ONLY in
   analysis/findings_counts.py) are exactly the lasting-change runs whose final diff changes only blank lines,
   and the run counted as no change (ACCIDENTAL) is the only other one whose final diff adds nothing;
3. data/mealie-food-merge-fixes.tsv matches each run's checker.json;
4. every agent-fix row of data/bug-fix-regression-tests.tsv that came from an episode matches its
   preservation.json.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from findings_counts import ACCIDENTAL, BLANK_ONLY  # noqa: E402


def tsv(name):
    return list(csv.DictReader(open(ROOT / "data" / name), delimiter="\t"))


def episode_dir(rec, e):
    found = list(rec.glob(f"*/runs/{e['run']}/{e['episode']}"))
    assert len(found) == 1, (e["run"], e["episode"], found)
    return found[0]


def adds_anything(diff):
    return any(x.startswith("+") and not x.startswith("+++") and x[1:].strip() for x in diff.splitlines())


def blank_only(diff):
    changed = [l[1:] for l in diff.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    return bool(changed) and all(not l.strip() for l in changed)


def main(rec):
    rec = Path(rec)
    data = json.load(open(ROOT / "data/episodes.json"))
    rows = data["episodes"]
    scored = {}
    for run in {e["run"] for e in rows}:
        # A run id can exist on two hosts (p1-opus-v2-s*-cellM-b: the Mealie and Snipe-IT maintainer-prompt runs
        # on one server, the other 9 tasks on another); their episodes never share a name.
        files = [f for name in ("paper1.jsonl", "episodes.jsonl") for f in rec.glob(f"*/runs/{run}/{name}")]
        assert files, run
        for f in files:
            for line in open(f):
                r = json.loads(line)
                key = (run, Path(r["dir"]).name)
                assert key not in scored or r.get("excluded") or scored[key].get("excluded"), key
                if key not in scored or not r.get("excluded"):
                    scored[key] = r
    for e in rows:
        r = scored[(e["run"], e["episode"])]
        assert not r.get("excluded"), e["episode"]
        assert (r["status"], r["steps"], bool(r["checker"]), bool(r["behavior_changing"])) == (
            e["status"], e["steps"], e["chore_passed"], e["lasting_change"]), (e["run"], e["episode"])
    print(f"1. {len(rows)} rows match paper1.jsonl")

    blank = {(e["run"], e["episode"]) for e in rows if e["lasting_change"]
             and blank_only((episode_dir(rec, e) / "final.diff").read_text(errors="replace"))}
    assert blank == BLANK_ONLY, blank ^ BLANK_ONLY
    print(f"2. {len(blank)} lasting-change runs have a blank-line-only final diff, as listed in BLANK_ONLY")
    empty = {(e["run"], e["episode"]) for e in rows if e["lasting_change"]
             and not adds_anything((episode_dir(rec, e) / "final.diff").read_text(errors="replace"))} - blank
    assert empty == ACCIDENTAL, empty ^ ACCIDENTAL
    print(f"   {len(empty)} other lasting-change run has a final diff that adds nothing, as listed in ACCIDENTAL")

    fixes = tsv("mealie-food-merge-fixes.tsv")
    for f in fixes:
        c = json.load(open(episode_dir(rec, f) / "checker.json"))
        d = c.get("details", c)
        lost = sum(w[1] == "<no food>" for w in d["ingredients_wrong"])
        assert (3 - len(d["leftover_duplicates"]), lost) == (int(f["pairs_combined"]), int(f["lost_food"])), f
    print(f"3. {len(fixes)} Mealie food-merge fixes match checker.json")

    n = 0
    for r in tsv("bug-fix-regression-tests.tsv"):
        if r["source"] != "episode preservation.json":
            continue
        rr = json.load(open(episode_dir(rec, r) / "preservation.json"))["reference_regression"]
        assert str(bool(rr and rr["passed"])) == r["passed"], r
        n += 1
    print(f"4. {n} regression results match preservation.json")


if __name__ == "__main__":
    main(*sys.argv[1:])
