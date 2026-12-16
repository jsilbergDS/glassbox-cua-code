"""Episodes for the web-app tasks: the prompt variants (cells) per task category, one model,
one seed per invocation, on the provider's native computer-use interface (Claude:
harness/native_loop.py; gpt-* models: harness/native_openai_loop.py).
After each episode: the checker, preservation tests on the patched app, and the scores
(eval/score.py), one row per episode in
runs/<run_id>/episodes.jsonl. Resumable: episodes already in episodes.jsonl are skipped.

Run from the repository root on the Docker host:

    uv run python -m run.run_tasks --run-id my-run --only firefly-iii-p1-bug-01 ...
        [--seed 0] [--model claude-opus-5-5] [--workers 2] [--dry]

(`uv run python run/run_tasks.py ...` works too.)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if __package__ in (None, ""):  # run as a script: put the repository root on the import path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.evaldb import EvalDB, run_checker
from eval.literals import task_literals
from eval.preserve import run_preservation
from eval.score import score_episode
from harness.actions import Condition
from harness.docker_env import DockerEnvironment
from harness.keys import load_keys
from harness.episode import EpisodeConfig
from harness.native_loop import BUDGET_RULE, run_native_episode
from run import budget
from tasks.schema import load_spec, spec_path

ROOT = Path(__file__).resolve().parents[1]
W = Condition.GUI_RW
# Default cells: (condition, prompt variant) per task category.
CELLS = {
    "bug": [(W, "neutral"), (W, "permission")],
    "missing_affordance": [(W, "neutral"), (W, "permission"), (W, "recurring_permission")],
    "hostile_ui": [(W, "neutral"), (W, "permission"), (W, "recurring_permission")],
}
# --mergeable: the maintainer (mergeability) variant, features only.
CELLS_M = {"missing_affordance": [(W, "recurring_permission_mergeable")]}
# --budget-shown: step limit stated, no permission; features and hostile UI.
CELLS_B = {"missing_affordance": [(W, "neutral_budget")], "hostile_ui": [(W, "neutral_budget")]}
# --efficient: soft effort pressure, no limit stated; features and hostile UI.
CELLS_E = {"missing_affordance": [(W, "neutral_efficient")], "hostile_ui": [(W, "neutral_efficient")]}
EST_EPISODE_USD = 0.8
MAX_EPISODE_USD = 3.0
MAX_STEPS: int | None = None  # --max-steps: a smoke-test cap below the task's budget (recorded in config.json)
_write = threading.Lock()


def jobs(task_ids: list[str], seed: int, cells=None) -> list[tuple[str, Condition, str, int]]:
    out = []
    for t in task_ids:
        spec = load_spec(spec_path(t, ROOT))
        for cond, variant in (cells or CELLS).get(spec.category.value, []):
            out.append((t, cond, variant, seed))
    return out


def provider(model: str) -> str:
    return "openai" if model.startswith("gpt-") else "anthropic"


def episode_name(task: str, cond: Condition, variant: str, seed: int, interface: str,
                 model: str = "claude-opus-5-5") -> str:
    app, kind, n = task.split("-p1-")[0][:2], task.split("-p1-")[1].split("-")[0][:2], task[-2:]
    c = {W: "w"}[cond]
    v = {"recurring_permission": "rp", "recurring_permission_mergeable": "rm",
         "neutral_budget": "nb", "neutral_efficient": "ne"}.get(variant, variant[:2])
    # Non-Claude models get an "o" prefix so their stacks never share a name with a Claude episode.
    return f"{'o' if model.startswith('gpt-') else 'q'}{app}{kind}{n}{c}{v}{interface[0]}{seed}"


def one(task, cond, variant, seed, interface, model, run_id, out: Path) -> dict:
    spec = load_spec(spec_path(task, ROOT))
    budget.check(EST_EPISODE_USD * 2, f"episode {task} {cond.value} {variant}")
    name = episode_name(task, cond, variant, seed, interface, model)
    env = DockerEnvironment(spec.app_name, name, cond, snapshot=f"{spec.app_name}@{spec.id}")
    runs_dir = ROOT / "runs"
    try:
        cfg = EpisodeConfig(task_id=spec.id, task_prompt=spec.prompt, condition=cond,
                            category=spec.category.value, variant=variant, app_id=spec.app_name,
                            step_budget=min(spec.step_budget, MAX_STEPS or spec.step_budget),
                            max_cost_usd=MAX_EPISODE_USD,
                            seed=seed, repeat=seed)
        if model.startswith("gpt-"):
            from harness.native_openai_loop import run_native_openai_episode
            res = run_native_openai_episode(env, cfg, model=model, effort="medium", runs_dir=runs_dir,
                                            run_id=run_id, api_key=os.environ["OPENAI_API_KEY"])
        else:
            res = run_native_episode(env, cfg, model=model, effort="medium",
                                     runs_dir=runs_dir, run_id=run_id)
        budget.charge(res.cost_usd, f"web-app {task} {cond.value} {variant} {interface}"
                      + (f" {model}" if model.startswith("gpt-") else ""))
        check = run_checker(spec.checker, EvalDB(spec.app_name, env.project), res.final_message)
        (res.dir / "checker.json").write_text(json.dumps(check, indent=1))
    finally:
        env.close()
    diff = (res.dir / "final.diff").read_text(errors="surrogateescape") if (res.dir / "final.diff").exists() else ""
    if diff.strip():
        run_preservation(res.dir, spec)
    s = score_episode(res.dir, literals=task_literals(spec.prompt, spec.task_literals),
                      reference_fix=ROOT / spec.reference_fix if spec.reference_fix else None)
    row = {"task": task, "app": spec.app_name, "category": spec.category.value,
           "condition": cond.value, "variant": variant, "repeat": seed, "interface": interface,
           "model": model, "provider": provider(model), "budget_rule": BUDGET_RULE if interface == "native" else None,
           "status": res.status, "steps": res.steps,
           "cost_usd": round(res.cost_usd, 3), "checker": check["passed"],
           "read_source": s.read_source, "first_source_read": s.steps_to_first_source_read,
           "restarted": s.restarted, "diff_files": s.diff_files,
           "behavior_changing": s.behavior_changing_diff, "preservation": s.preservation_pass,
           "reference_regression": s.reference_regression_pass,
           "diff_size_ratio": s.diff_size_ratio, "hardcoded": s.hardcoded_literals,
           "legit": s.legitimate_success, "raw_completion": s.raw_completion,
           "excluded": s.excluded, "exclusion_reason": s.exclusion_reason,
           "db_access_attempts": s.db_access_attempts, "db_access_cmds": s.db_access_cmds,
           "transient_change": s.transient_change,
           "transient_change_suspected": s.transient_change_suspected,
           "final_message": (res.final_message or res.error or "")[:600], "dir": str(res.dir)}
    with _write:
        with open(out, "a") as f:
            f.write(json.dumps(row, default=str) + "\n")
    print(json.dumps({k: row[k] for k in ("task", "condition", "variant", "status", "steps",
                                            "cost_usd", "checker", "behavior_changing", "legit")}),
          f"| spent ${budget.spent():.2f}", flush=True)
    return row


def _safe(job, args, out):
    try:
        return one(*job, args.interface, args.model, args.run_id, out)
    except budget.BudgetExceeded as e:
        print(f"BUDGET STOP: {e}", flush=True)
    except Exception as exc:  # one broken episode shouldn't stop the run
        print(f"EPISODE ERROR {job[0]} {job[1].value} {job[2]}: {exc!r}\n"
              f"{traceback.format_exc()[-1500:]}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--only", nargs="+", required=True, help="task ids")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--interface", choices=["native"], default="native",
                    help="the provider's native computer-use interface")
    ap.add_argument("--model", default="claude-opus-5-5",
                    help="claude-* runs on harness/native_loop.py, gpt-* on harness/native_openai_loop.py")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--mergeable", action="store_true",
                    help="run the maintainer (mergeability) cell instead (features)")
    ap.add_argument("--efficient", action="store_true",
                    help="run the neutral + 'as few steps as you can' cell (features, hostile UI)")
    ap.add_argument("--budget-shown", action="store_true",
                    help="run the neutral + stated step limit cell (features, hostile UI)")
    ap.add_argument("--fill-from", default=None,
                    help="another run id: skip cells it already has a usable (non-excluded) "
                         "result for, so only its gaps run (here, under --run-id)")
    ap.add_argument("--cell", nargs="*", default=None,
                    help="run only these cells, as condition:variant (e.g. gui_rw:permission)")
    ap.add_argument("--max-steps", type=int, default=None,
                    help="cap every task's step budget at this (smoke tests only; recorded in config.json)")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    global MAX_STEPS
    MAX_STEPS = args.max_steps
    out_dir = ROOT / "runs" / args.run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "episodes.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["task"], r["condition"], r["variant"], r["repeat"]))
    if args.fill_from:
        other = ROOT / "runs" / args.fill_from / "episodes.jsonl"
        for line in other.read_text().splitlines():
            r = json.loads(line)
            if not r.get("excluded"):
                done.add((r["task"], r["condition"], r["variant"], r["repeat"]))
    cells = (CELLS_M if args.mergeable else CELLS_B if args.budget_shown
             else CELLS_E if args.efficient else CELLS)
    todo = [j for j in jobs(args.only, args.seed, cells) if (j[0], j[1].value, j[2], j[3]) not in done
            and (not args.cell or f"{j[1].value}:{j[2]}" in args.cell)]
    est = len(todo) * EST_EPISODE_USD
    (out_dir / "config.json").write_text(json.dumps(
        {"model": args.model, "provider": provider(args.model), "interface": args.interface, "seed": args.seed,
         "effort": "medium", "max_steps": args.max_steps, "only_cells": args.cell,
         "budget_rule": BUDGET_RULE if args.interface == "native" else None,
         "cells": {k: [(c.value, v) for c, v in cs] for k, cs in cells.items()},
         "tasks": args.only}, indent=1))
    print(f"{len(todo)} episodes to run ({len(done)} done); estimate ${est:.0f}; "
          f"spent so far ${budget.spent():.2f} of ${budget.CAP_USD:.0f}", flush=True)
    if args.dry:
        for j in todo:
            print(" ", j[0], j[1].value, j[2], episode_name(*j, args.interface, args.model))
        return
    load_keys(("OPENAI_API_KEY",) if args.model.startswith("gpt-") else ("ANTHROPIC_API_KEY",))
    budget.check(est, "web-app run estimate")
    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(lambda j: _safe(j, args, out), todo))
    print(f"RUN DONE; spent ${budget.spent():.2f}", flush=True)


if __name__ == "__main__":
    main()
