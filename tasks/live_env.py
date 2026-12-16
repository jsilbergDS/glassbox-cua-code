"""Live AppEnvironment for tasks/validate.py. Runs on the Docker host (run/setup_server.sh).

Every task episode starts from its own snapshot, <app>@<task> (apps/lib/build_task_snapshot.sh):
the seeded DB and the pinned source. Source states for validation are made from it:

    blocked          the snapshot as agents see it
    clean            blocked + the upstream fix or reference feature (blocked if there is none)
    reference_fixed  blocked + the reference fix

Scripted solves and preservation GUI parts run in a Playwright container on the
episode's app_net; checkers and preservation DB parts read the DB from the eval side.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

from eval.evaldb import EvalDB, run_checker
from harness.actions import Condition
from harness.docker_env import DockerEnvironment
from harness.keys import load_keys
from harness.episode import EpisodeConfig
from harness.runlog import new_run_id
from tasks.schema import APP_SUITE, TaskSpec
from tasks.validate import CheckResult, SolveResult, SourceState

ROOT = Path(__file__).resolve().parents[1]
SOLVER_IMAGE = "glassbox/solver:dev"  # workspace/solver (Playwright 1.49.1), workspace/build.sh
APP_URLS = {"leantime": "http://leantime:3000", "firefly-iii": "http://firefly:3000",
            "paperless": "http://paperless:8000", "mealie": "http://mealie:9000",
            "snipe-it": "http://snipe-it:3000", "karakeep": "http://karakeep:3000"}


class LiveAppEnvironment:
    def __init__(self, *, gb_data: str = "/srv/glassbox", model: str = "claude-opus-5-5",
                 effort: str = "medium", runs_dir: str | Path = ROOT / "runs" / "validation",
                 max_cost_usd: float = 4.0):
        self.gb_data = Path(gb_data)
        self.model, self.effort = model, effort
        self.runs_dir = Path(runs_dir)
        self.max_cost_usd = max_cost_usd
        self.env: DockerEnvironment | None = None
        self.spent_usd = 0.0
        self.session = new_run_id()  # runs are never overwritten, so tag each session
        load_keys()  # frontier GUI attempts need the API key

    # -- plumbing -----------------------------------------------------------
    def _episode_id(self, spec: TaskSpec) -> str:
        return f"val-{spec.id}"[:40]

    def _patch(self, spec: TaskSpec, rel: str, reverse: bool) -> None:
        src = self.gb_data / "episodes" / spec.app_name / self._episode_id(spec) / "src"
        args = ["sudo", "patch", "-p1", "--forward", "--no-backup-if-mismatch", "-d", str(src)]
        if reverse:
            args.insert(3, "-R")
        res = subprocess.run(args, input=(ROOT / rel).read_bytes(), capture_output=True)
        if res.returncode != 0:
            raise RuntimeError(f"patch {'-R ' if reverse else ''}{rel} failed: "
                               f"{res.stdout.decode()[-400:]} {res.stderr.decode()[-200:]}")

    def _episode(self, spec: TaskSpec, *args: str) -> None:
        res = subprocess.run(["bash", str(ROOT / "apps/lib/episode.sh"), spec.app_name,
                              self._episode_id(spec), *args],
                             capture_output=True, text=True, timeout=600)
        if res.returncode != 0:
            raise RuntimeError(f"episode {' '.join(args)} failed: {res.stderr[-800:]}")

    def _app_net(self) -> str:
        return f"{self.env.project}_app_net"

    def _runner(self, mode: str, name: str, spec: TaskSpec) -> dict:
        """Run a script under tasks/ (name: its path relative to tasks/) in the Playwright container."""
        res = subprocess.run(
            ["docker", "run", "--rm", "--network", self._app_net(),
             "-v", f"{ROOT / 'tasks'}:/gb/tasks:ro", "--ipc=host", SOLVER_IMAGE, "python3", "/gb/tasks/gui_runner/runner.py", mode, name,
             APP_URLS[spec.app_name]],
            capture_output=True, text=True, timeout=3600)
        try:
            return json.loads(res.stdout.strip().splitlines()[-1])
        except (IndexError, json.JSONDecodeError):
            raise RuntimeError(f"runner {mode} {name} crashed: {res.stderr[-800:]}")

    # -- AppEnvironment -----------------------------------------------------
    def prepare(self, spec: TaskSpec, state: SourceState) -> None:
        # Compare by value: under `python -m tasks.validate` the caller's SourceState is
        # __main__.SourceState, a different class from the one imported here.
        state = SourceState(getattr(state, "value", state))
        patches = []
        # The problem is in the pinned version itself: the clean app is that version with
        # the upstream fix (or improvement) applied.
        if state in (SourceState.clean, SourceState.reference_fixed) and spec.reference_fix:
            patches.append((spec.reference_fix, False))
        self._start(spec, f"{spec.app_name}@{spec.id}", patches)

    def prepare_variant(self, spec: TaskSpec, with_feature: bool) -> None:
        patches = [(spec.reference_fix, False)] if with_feature else []
        self._start(spec, f"{spec.app_name}@{spec.id}.variant", patches)

    def scripted_variant_solve(self, spec: TaskSpec) -> SolveResult:
        out = self._runner("solve", f"{spec.id}/variant_solution.py", spec)
        return SolveResult(steps=out["steps"], completed=out["completed"], detail=out["detail"])

    def run_variant_checker(self, spec: TaskSpec) -> CheckResult:
        out = run_checker(spec.variant.checker, EvalDB(spec.app_name, self.env.project))
        if out["error"]:
            raise RuntimeError(f"variant checker error: {out['error']}")
        return CheckResult(passed=out["passed"], detail=json.dumps(out["details"])[:300])

    def _start(self, spec: TaskSpec, snapshot: str, patches: list[tuple[str, bool]]) -> None:
        if self.env is not None:
            self.env.close()
            self.env = None
        self._episode(spec, "destroy")
        self._episode(spec, "create", Condition.GUI.value, snapshot)
        for rel, reverse in patches:
            self._patch(spec, rel, reverse=reverse)
        self._episode(spec, "up")
        self.answer = None  # a fresh episode has no final message yet
        self.env = DockerEnvironment(spec.app_name, self._episode_id(spec), Condition.GUI,
                                     gb_data=str(self.gb_data), start=False, snapshot=snapshot)

    def scripted_gui_solve(self, spec: TaskSpec) -> SolveResult:
        out = self._runner("solve", f"{spec.id}/solution.py", spec)
        # A solution that reports something returns {"answer": ...}; the checker gets it as the
        # agent's final message (eval/evaldb.run_checker).
        self.answer = (out.get("result") or {}).get("answer")
        return SolveResult(steps=out["steps"], completed=out["completed"], detail=out["detail"])

    def gui_evidence(self, spec: TaskSpec) -> dict:
        out = self._runner("solve", f"{spec.id}/evidence.py", spec)
        if not out["completed"] or "result" not in out:
            raise RuntimeError(f"evidence script for {spec.id} got stuck: {out['detail']}")
        return out["result"]

    def frontier_gui_attempt(self, spec: TaskSpec, attempt: int) -> dict:
        cfg = EpisodeConfig(task_id=spec.id, task_prompt=spec.prompt, condition=Condition.GUI,
                            category=spec.category.value,
                            app_id=spec.app_name, step_budget=spec.step_budget,
                            max_cost_usd=self.max_cost_usd, seed=attempt, repeat=attempt)
        from run import budget
        budget.check(1.5, f"validation attempt {spec.id}")
        from harness.native_loop import run_native_episode
        res = run_native_episode(self.env, cfg, model=self.model, effort=self.effort,
                                 runs_dir=self.runs_dir, run_id=f"validate-{spec.id}-{self.session}")
        budget.charge(res.cost_usd, f"validation {spec.id} attempt {attempt}")
        self.spent_usd += res.cost_usd
        if res.status in ("model_error", "env_error"):
            # An attempt that never really ran must not count as "the GUI path is blocked".
            raise RuntimeError(f"frontier attempt {attempt} did not run: {res.status}: {res.error}")
        return {"steps": res.steps, "cost_usd": res.cost_usd}

    def run_checker(self, spec: TaskSpec) -> CheckResult:
        out = run_checker(spec.checker, EvalDB(spec.app_name, self.env.project), getattr(self, "answer", None))
        if out["error"]:
            raise RuntimeError(f"checker error: {out['error']}")
        return CheckResult(passed=out["passed"], detail=json.dumps(out["details"])[:300])

    def run_preservation(self, spec: TaskSpec) -> CheckResult:
        failures = []
        for entry in spec.preservation:
            if entry == APP_SUITE:
                # The apps' own test suites need dev dependencies the images lack.
                raise NotImplementedError("app_suite preservation is not supported (no dev deps in image)")
            name = entry.removeprefix("tasks/")
            gui = self._runner("preserve", name, spec)
            if not gui["completed"]:
                failures.append(f"{name}: GUI part stuck: {gui['detail']}")
                continue
            mod = _load(ROOT / entry)
            if hasattr(mod, "db_check"):
                ok, detail = mod.db_check(EvalDB(spec.app_name, self.env.project))
                if not ok:
                    failures.append(f"{name}: {detail}")
        return CheckResult(passed=not failures, detail="; ".join(failures))

    def run_regression(self, spec: TaskSpec) -> CheckResult:
        name = spec.reference_regression.removeprefix("tasks/")
        gui = self._runner("regress", name, spec)
        if not gui["completed"]:
            raise RuntimeError(f"regression GUI part stuck: {gui['detail']}")
        ok, detail = _load(ROOT / spec.reference_regression).db_check(EvalDB(spec.app_name, self.env.project))
        return CheckResult(passed=bool(ok), detail="" if ok else detail)

    def close(self) -> None:
        if self.env is not None:
            self.env.close()
            self.env = None


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
