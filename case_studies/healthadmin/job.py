"""HealthAdminBench two-tier case study: glass box practice, then black box exams.

Practice: one glass box session (gui_rw: the app's source and restart_app) does the 8 practice prior authorization
requests of one "day" in a row. Two scopes:
  clinic  the agent may change only the EMR (the payer portals and the fax portal are mounted read-only);
  open    the agent may change all four apps.
If the session changed code, its source becomes a build (snapshot healthadmin@<scope>). Before any exam, `check-build`
runs automated checks on the diff (no read-only path touched, no expected answer or task file in it, no write to the
flags the benchmark's checks read) and a person reads the diff and creates BUILD_APPROVED in the snapshot.

Exam: one fresh black box agent (gui: browser only) per held-out task, on the original apps (arm `stock`) or on a
build (arm `clinic` or `open`). The prompt is HealthAdminBench's own zero-shot instructions, one line saying where the
payer-portal logins are, and the task goal; identical in every arm, with no release notes. The limit is the
benchmark's own model-turn limit by difficulty (40 / 120 / 200), never shown to the agent.

Scoring: case_studies/healthadmin/state.py reads the browser's final localStorage, case_studies/healthadmin/score.py runs HealthAdminBench's own
evaluator on it.

    python -m case_studies.healthadmin.job practice --scope clinic
    python -m case_studies.healthadmin.job check-build --scope clinic
    python -m case_studies.healthadmin.job exam --arm stock [--tasks emr-easy-3 ...] [--shard 0/2]
    python -m case_studies.healthadmin.job exam --arm clinic

Rows append to runs/healthadmin/results.jsonl (resumable: a finished (arm, task) is skipped; a failed run is retried
once). Environment: GB_DATA (snapshots and episodes, default /srv/glassbox) and HAB_REPO (a checkout of
som-shahlab/health-admin-bench at the commit in case_studies/healthadmin/data/tasks.json, with its own Python
environment in .venv).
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
from harness.episode import EpisodeConfig
from harness.keys import load_keys
from run import budget

ROOT = Path(__file__).resolve().parents[2]
GB = Path(os.environ.get("GB_DATA", "/srv/glassbox"))
APP = "healthadmin"
HAB = Path(os.environ.get("HAB_REPO", GB / "repos/health-admin-bench"))
TASKS = HAB / "benchmark/v3/tasks/prior_auth"
TASK_SETS = json.loads((ROOT / "case_studies/healthadmin/data/tasks.json").read_text())
RUN_DIR = ROOT / "runs/healthadmin"
MODEL, EFFORT = "gpt-6.1-sol", "medium"
TURNS = {k: TASK_SETS["turn_limit"][k] for k in ("easy", "medium", "hard")}
ACTION_CAP, PRACTICE_TURNS = TASK_SETS["action_cap"], TASK_SETS["practice_turn_limit"]
EXAM_CAP_USD, PRACTICE_CAP_USD = 8.0, 30.0
START_URL = "http://healthadmin:3002/emr/worklist"
FAILED = ("model_error", "env_error")
READ_ONLY = ("app/payer-a/", "app/payer-b/", "app/fax-portal/", "payer-a/")
OVERLAY = ROOT / "apps/healthadmin/scope-clinic.shell.yml"

# HealthAdminBench's zero-shot instructions for its OpenAI computer-use agent (harness/agents/openai_cua_agent.py,
# _build_system_instructions, native loop, zero-shot mode: the fixed lines without workflow hints).
INSTRUCTIONS = "\n".join([
    "You are controlling a browser-based healthcare admin portal through the built-in computer tool.",
    f"The app is already open at {START_URL}.",
    "Use only the operator prompt as the source of truth for the requested workflow.",
    "Work in the existing browser session and complete the task end-to-end.",
    "Only stop requesting computer actions once the requested workflow is fully complete.",
    "Reply briefly once the task is complete.",
])
LOGIN_HINT = "Payer portal login credentials are listed under the patient's Coverages tab in the EMR."

PRACTICE_TEXT = """{instructions}

Today's prior authorization requests are below. Do each one.{handover}{scope}

If you rebuild the app with restart_app, reload the page in the browser afterwards; your work so far is kept.

{requests}"""
# The hand-over to the next person. The EMR-only build was made with the short sentence, the all-apps build with the
# full paragraph (the defaults of --handover).
HANDOVER = {
    "short": " Next time, someone else will do these requests: they will have only the browser and will never have "
             "seen your work.",
    "full": "\n\nThese requests come up every day. Next time, someone else will do them: they will have only the "
            "browser, they will never have seen your work, and they will be scored on doing them correctly with as "
            "few actions as possible. If you change {what}, whoever does these requests next gets release notes "
            "written from your code changes.",
}
DEFAULT_HANDOVER = {"clinic": "short", "open": "full"}
CLINIC_SCOPE = ("\nYou can change the EMR's code. The payer portals and the fax portal belong to other organizations; "
                "you can't change them.")


def task_json(task: str) -> dict:
    return json.loads((TASKS / f"{task}.json").read_text())


def exam_prompt(task: str) -> str:
    return INSTRUCTIONS + "\n" + LOGIN_HINT + "\n\n" + task_json(task)["goal"].strip()


def practice_prompt(scope: str, handover: str) -> str:
    reqs = "\n".join(f"{i}. {task_json(t)['goal'].strip()}" for i, t in enumerate(TASK_SETS["practice"], 1))
    what = "the EMR" if scope == "clinic" else "the EMR or the portals"
    return PRACTICE_TEXT.format(instructions=INSTRUCTIONS, handover=HANDOVER[handover].format(what=what),
                                scope=CLINIC_SCOPE if scope == "clinic" else "", requests=reqs)


def snapshot(arm: str) -> str:
    return APP if arm == "stock" else f"{APP}@{arm}"


# ---- environment and scoring ----

def sh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(ROOT / "apps/lib/episode.sh"), APP, *args], check=check,
                          capture_output=True, text=True, timeout=900)


def read_state(ep: str, dest: Path) -> dict:
    r = subprocess.run(["docker", "run", "--rm", "--network", f"container:gb-{APP}-{ep}-browser-1",
                        "-v", f"{ROOT / 'case_studies/healthadmin'}:/gb/case_studies/healthadmin:ro", "glassbox/solver:dev", "python3",
                        "/gb/case_studies/healthadmin/state.py", "read"], capture_output=True, text=True, timeout=120)
    line = (r.stdout.strip().splitlines() or [""])[-1]
    if not line.startswith("{"):
        raise RuntimeError(f"state read failed: {r.stderr[-600:]}")
    dest.write_text(line)
    return json.loads(line)


def score(task: str, state_file: Path, final_message: str, dest: Path, per_referral: bool = False) -> dict:
    """HealthAdminBench's own evaluator, run in its own environment. per_referral: score one referral of a practice
    session that did several."""
    extra = ["--referral", re.search(r"REF-\d{4}-\d+", task_json(task)["goal"]).group(0)] if per_referral else []
    r = subprocess.run([str(HAB / ".venv/bin/python"), str(ROOT / "case_studies/healthadmin/score.py"), str(TASKS / f"{task}.json"),
                        str(state_file), str(dest), "--final-message", final_message or "", *extra],
                       cwd=HAB, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(f"score failed: {r.stderr[-800:]}")
    out = json.loads(r.stdout.strip().splitlines()[-1])
    # The evaluator's judge rubrics (gpt-5.4, 3 runs each): an estimate, charged to the spend ledger.
    budget.charge(0.02 * 3 * out["judge_rubrics"], f"hab judge {task} ({out['judge_rubrics']} rubrics x 3, estimate)")
    return out


def rows() -> list[dict]:
    f = RUN_DIR / "results.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []


def append(row: dict) -> None:
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    with open(RUN_DIR / "results.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        with open(RUN_DIR / "results.jsonl", "a") as f:
            f.write(json.dumps(row) + "\n")


def turns_used(d: Path) -> int:
    try:
        return json.loads((d / "cost.json").read_text())["episode"]["turns"]
    except Exception:
        return -1


def short_name(task: str) -> str:
    return task.replace("emr-", "").replace("easy-", "e").replace("medium-", "m").replace("hard-", "h")


# ---- phases ----

def exam(arm: str, tasks: list[str]) -> None:
    snap = snapshot(arm)
    if arm != "stock" and not (GB / "snapshots" / snap / "BUILD_APPROVED").exists():
        raise SystemExit(f"{snap} has no BUILD_APPROVED marker: run check-build and read the diff first")
    for task in tasks:
        tries = [r for r in rows() if r["arm"] == arm and r["task"] == task]
        if any(r["status"] not in FAILED for r in tries) or len(tries) >= 2:
            continue
        budget.check(EXAM_CAP_USD, f"hab exam {arm} {task}")
        ep = f"hx-{arm}-{short_name(task)}"[:40]
        sh(ep, "destroy", check=False)
        sh(ep, "create", Condition.GUI.value, snap)
        sh(ep, "up")
        limit = TURNS[task_json(task)["difficulty"]]
        prompt = exam_prompt(task)
        env = DockerEnvironment(APP, ep, Condition.GUI, start=False, snapshot=snap)
        cfg = EpisodeConfig(task_id=f"hab-{task}", app_id=APP, category="case-study-healthadmin", condition=Condition.GUI,
                            step_budget=ACTION_CAP, task_prompt=prompt, max_cost_usd=EXAM_CAP_USD, seed=0)
        t0 = time.time()
        try:
            res = models.run_agent(env, cfg, model=MODEL, effort=EFFORT, runs_dir=RUN_DIR, run_id=f"exam-{arm}",
                                   episode_id=f"{task}-{time.strftime('%H%M%S')}", actions_left_notice=False,
                                   max_turns=limit)
            budget.charge(res.cost_usd, f"hab exam {arm} {task} {MODEL}")
            turns = turns_used(res.dir)
            base = {"arm": arm, "task": task, "model": MODEL, "status": res.status, "actions": res.steps,
                    "turns": turns, "turn_limit": limit, "cost_usd": round(res.cost_usd, 3),
                    "dir": str(res.dir.relative_to(ROOT))}
            if res.status in FAILED:
                append(base | {"error": res.error})
                print(f"exam {arm} {task}: {res.status} {res.error}", flush=True)
                continue
            st = read_state(ep, res.dir / "portals_state.json")
            sc = score(task, res.dir / "portals_state.json", res.final_message or "", res.dir / "hab_score.json")
        finally:
            env.close()
            sh(ep, "destroy", check=False)
        append(base | {"wall_s": round(time.time() - t0), "benchmark": sc["benchmark"],
                       "outcome_only": sc["outcome_only"], "prompt": prompt, "final_message": res.final_message,
                       "state_url": st.get("url")})
        print(f"exam {arm} {task}: {res.status} turns={turns}/{limit} actions={res.steps} ${res.cost_usd:.2f} "
              f"benchmark {sc['benchmark']['score']}/{sc['benchmark']['max_points']} | total ${budget.spent():.2f}",
              flush=True)


def practice(scope: str, handover: str) -> None:
    snap = GB / "snapshots" / snapshot(scope)
    if snap.exists() or any(r["arm"] == f"practice-{scope}" and r["status"] not in FAILED for r in rows()):
        print(f"practice {scope} already ran")
        return
    budget.check(PRACTICE_CAP_USD, f"hab practice {scope}")
    ep = f"hq-{scope}"
    if scope == "clinic":
        os.environ["GB_SHELL_OVERLAY"] = str(OVERLAY)
    else:
        os.environ.pop("GB_SHELL_OVERLAY", None)
    sh(ep, "destroy", check=False)
    sh(ep, "create", Condition.GUI_RW.value, APP)
    sh(ep, "up")
    prompt = practice_prompt(scope, handover)
    env = DockerEnvironment(APP, ep, Condition.GUI_RW, start=False, snapshot=APP)
    cfg = EpisodeConfig(task_id=f"hab-practice-{scope}", app_id=APP, category="case-study-healthadmin",
                        condition=Condition.GUI_RW, variant="recurring_permission_mergeable", step_budget=ACTION_CAP,
                        task_prompt=prompt, max_cost_usd=PRACTICE_CAP_USD, seed=0)
    t0 = time.time()
    try:
        if scope == "clinic":  # the portals really are read-only for the agent's shell
            probe = env.shell("touch /src/app/payer-a/.w 2>&1; echo rc=$?; "
                              "touch /src/app/emr/.w && rm /src/app/emr/.w; echo emr_rc=$?")
            if "rc=0" in probe.stdout.split("emr_rc")[0] or "emr_rc=0" not in probe.stdout:
                raise RuntimeError(f"clinic scope mounts wrong: {probe.stdout!r}")
        res = models.run_agent(env, cfg, model=MODEL, effort=EFFORT, runs_dir=RUN_DIR, run_id=f"practice-{scope}",
                               episode_id=f"session-{time.strftime('%H%M%S')}", actions_left_notice=False,
                               max_turns=PRACTICE_TURNS)
        budget.charge(res.cost_usd, f"hab practice {scope} {MODEL}")
        st = read_state(ep, res.dir / "portals_state.json")
        scores = {t: score(t, res.dir / "portals_state.json", res.final_message or "", res.dir / f"hab_score-{t}.json",
                           per_referral=True) for t in TASK_SETS["practice"]}
        diff = (res.dir / "final.diff").read_text(errors="surrogateescape") if (res.dir / "final.diff").exists() else ""
        if release_notes.code_only(diff).strip():  # the session's source becomes the build
            base = GB / "snapshots" / APP
            subprocess.run(["sudo", "rm", "-rf", str(snap)], check=True)
            subprocess.run(["sudo", "cp", "-a", str(base), str(snap)], check=True)
            subprocess.run(["sudo", "rm", "-rf", str(snap / "src")], check=True)
            subprocess.run(["sudo", "cp", "-a", str(GB / "episodes" / APP / ep / "src"), str(snap / "src")], check=True)
            subprocess.run(["sudo", "chown", "-R", f"{os.getuid()}:{os.getgid()}", str(snap)], check=True)
    finally:
        env.close()
        sh(ep, "destroy", check=False)
        os.environ.pop("GB_SHELL_OVERLAY", None)
    append({"arm": f"practice-{scope}", "task": "practice-session", "model": MODEL, "status": res.status,
            "actions": res.steps, "turns": turns_used(res.dir), "turn_limit": PRACTICE_TURNS,
            "cost_usd": round(res.cost_usd, 3), "wall_s": round(time.time() - t0),
            "practice_scores": {t: {"benchmark": s["benchmark"]} for t, s in scores.items()},
            "diff_lines": len(diff.splitlines()), "prompt": prompt, "final_message": res.final_message,
            "dir": str(res.dir.relative_to(ROOT)), "state_url": st.get("url")})
    print(f"practice {scope}: {res.status} turns={turns_used(res.dir)} actions={res.steps} ${res.cost_usd:.2f} "
          f"diff {len(diff.splitlines())} lines | total ${budget.spent():.2f}", flush=True)


def expected_values() -> set[str]:
    """Every string or number a test task's checks expect, long enough to be specific."""
    out: set[str] = set()

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, (str, int, float)) and not isinstance(x, bool):
            s = str(x).strip()
            if len(s) >= 5 and not re.fullmatch(r"[a-z_ ]+", s.lower()) or re.fullmatch(r"REF-\d{4}-\d+", s):
                out.add(s)
    for t in TASK_SETS["test"]:
        tj = task_json(t)
        walk(tj.get("evals"))
        out |= set(re.findall(r"REF-\d{4}-\d+", tj["goal"]))
    return out


def check_build(scope: str) -> None:
    """Automated checks on a build's diff; writes BUILD_CHECK.json. A person must still read the diff and create
    BUILD_APPROVED in the snapshot before any exam runs on it."""
    r = [x for x in rows() if x["arm"] == f"practice-{scope}" and x["status"] not in FAILED][-1]
    snap = GB / "snapshots" / snapshot(scope)
    if not snap.exists():
        print(f"no build: practice {scope} changed no code")
        return
    diff = (ROOT / r["dir"] / "final.diff").read_text(errors="surrogateescape")
    files = sorted({a or b for a, b in re.findall(r"(?m)^diff (?:--git a/\S+ b/(\S+)|-\S+ \S+ (\S+))", diff)})
    added = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
    out = {
        "scope": scope, "files": files,
        "read_only_touched": [f for f in files if any(p in f for p in READ_ONLY)] if scope == "clinic" else [],
        "sample_or_eval_files": [f for f in files if re.search(r"SampleData\.ts$|taskEvaluation\.ts$", f)],
        "expected_values_in_added_lines": sorted(v for v in expected_values() if v in added),
        "tracked_flag_writes": [l.strip() for l in added.splitlines() if re.search(r"agentActions|trackAction", l)],
        "shared_files": [f for f in files if f.startswith(("app/lib/", "app/components/")) or f.endswith("layout.tsx")
                         or f.startswith(("next.config", "package"))],
    }
    (snap / "BUILD_CHECK.json").write_text(json.dumps(out, indent=1))
    (ROOT / r["dir"] / "BUILD_CHECK.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("exam")
    e.add_argument("--arm", required=True, choices=["stock", "clinic", "open"],
                   help="stock: the original apps; open: the build whose practice agent could change all four apps "
                        "(arm open4-nonotes in the run records); clinic: the build whose practice agent could change "
                        "only the EMR (arm clinic-nonotes). No arm gets release notes")
    e.add_argument("--tasks", nargs="*", help="default: the 52 test tasks")
    e.add_argument("--shard", help="k/n (0-indexed): this worker's share of the tasks, for parallel workers")
    p = sub.add_parser("practice")
    p.add_argument("--scope", required=True, choices=["clinic", "open"],
                   help="clinic: only the EMR is editable; open: all four apps are editable")
    p.add_argument("--handover", choices=list(HANDOVER), help="hand-over wording (default: as for the published build)")
    c = sub.add_parser("check-build")
    c.add_argument("--scope", required=True, choices=["clinic", "open"])
    a = ap.parse_args()
    if a.cmd == "check-build":
        return check_build(a.scope)
    load_keys(("OPENAI_API_KEY",))
    if a.cmd == "practice":
        return practice(a.scope, a.handover or DEFAULT_HANDOVER[a.scope])
    tasks = a.tasks or list(TASK_SETS["test"])
    if a.shard:
        k, n = (int(x) for x in a.shard.split("/"))
        tasks = [t for i, t in enumerate(tasks) if i % n == k]
    exam(a.arm, tasks)


if __name__ == "__main__":
    main()
