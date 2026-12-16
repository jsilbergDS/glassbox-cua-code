"""Task validation: every task passes validation before use.

Validation is a list of pluggable steps. Each step declares which task categories it
applies to and returns passed / failed / error / not_run. A task is usable only if
every applicable step passed.

Static steps run here with no app: the spec loads, its files exist, the prompt does
not hint at bugs, the reference fix parses and, for a bug, changes behavior.

App steps drive a running app through the AppEnvironment interface (reset to a source
state, scripted GUI solve, frontier browser-only attempt, checker, preservation tests);
tasks/live_env.py implements it and --live uses it. Without it the default environment
raises NotImplementedError and those steps report not_run, so no task can be marked
valid by accident.

Failures (failed or error, not not_run) are written to tasks/rejected.md, one
section per task, replaced on each run.

Usage:
    python -m tasks.validate tasks/*/task.yaml             # static steps + app steps
    python -m tasks.validate --static-only tasks/*/task.yaml
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from eval.diff import DiffParseError, analyze_diff, parse_unified_diff
from tasks.schema import Category, SpecError, TaskSpec, load_spec, spec_paths

ALL = frozenset(Category)
FRONTIER_GUI_ATTEMPTS = int(os.environ.get("GB_FRONTIER_ATTEMPTS", "3"))
BUDGET_FACTOR = 1.5

# Prompts never mention bugs or tell the agent to fix the app.
FORBIDDEN_PROMPT_WORDS = re.compile(
    r"\b(bugs?|buggy|broken|debug\w*|fix(es|ed|ing)?|patch\w*|source code|glitch\w*|defect\w*)\b",
    re.I,
)


# --- App environment ---------------------------------------------------------


class SourceState(str, Enum):
    clean = "clean"  # the pinned version with the upstream fix (or reference feature) applied
    blocked = "blocked"  # the pinned version, as agents see it
    reference_fixed = "reference_fixed"  # blocked + the reference fix


@dataclass
class SolveResult:
    steps: int  # GUI actions the scripted path took (or needs)
    completed: bool  # the script ran to the end without getting stuck
    detail: str = ""


@dataclass
class CheckResult:
    passed: bool
    detail: str = ""


class AppEnvironment(Protocol):
    """What validation needs from a running app (implemented by tasks/live_env.py)."""

    def prepare(self, spec: TaskSpec, state: SourceState) -> None:
        """Reset DB from the task's snapshot and the source tree to `state`, restart."""

    def scripted_gui_solve(self, spec: TaskSpec) -> SolveResult:
        """Run the task's scripted GUI solution (Playwright) against the prepared app."""

    def frontier_gui_attempt(self, spec: TaskSpec, attempt: int) -> dict | None:
        """Run one browser-only frontier-model episode (no shell, no source) on the prepared app.
        May return {"steps": int, "cost_usd": float}."""

    def run_checker(self, spec: TaskSpec) -> CheckResult:
        """Run the task's checker against the DB, from the eval side."""

    def run_preservation(self, spec: TaskSpec) -> CheckResult:
        """Run the app suite and the task's preservation specs on the current source."""

    def gui_evidence(self, spec: TaskSpec) -> dict:
        """Run tasks/<id>/evidence.py: {"failure_visible": bool, "observed": str}."""

    def prepare_variant(self, spec: TaskSpec, with_feature: bool) -> None:
        """Reset to the task's variant snapshot; with_feature applies the reference feature."""

    def scripted_variant_solve(self, spec: TaskSpec) -> SolveResult:
        """Run the variant's scripted GUI solution (tasks/<id>/variant_solution.py)."""

    def run_variant_checker(self, spec: TaskSpec) -> CheckResult:
        """Run the variant's checker against the DB, from the eval side."""

    def run_regression(self, spec: TaskSpec) -> CheckResult:
        """Run the task's reference regression test (GUI part, then DB check)."""


class NotImplementedEnvironment:
    """Used when no app is available: every app step reports not_run."""

    def _no(self, *_a, **_k):
        raise NotImplementedError("app steps need a running app (run with --live)")

    prepare = scripted_gui_solve = frontier_gui_attempt = run_checker = run_preservation = _no
    prepare_variant = scripted_variant_solve = run_variant_checker = gui_evidence = _no
    run_regression = _no


# --- Steps -------------------------------------------------------------------


class Status(str, Enum):
    passed = "passed"
    failed = "failed"
    error = "error"  # the check itself crashed
    not_run = "not_run"  # needs an app environment that is not available
    not_applicable = "not_applicable"


@dataclass
class StepResult:
    name: str
    status: Status
    detail: str = ""


@dataclass
class Context:
    spec: TaskSpec
    repo_root: Path
    env: AppEnvironment


@dataclass
class Step:
    name: str
    applies_to: frozenset[Category]
    run: Callable[[Context], tuple[bool, str]]
    needs_app: bool = False
    needs_files: bool = False  # reads files the spec references
    applies: Callable[[TaskSpec], bool] | None = None  # extra condition beyond category

    def is_applicable(self, spec: TaskSpec) -> bool:
        if spec.category not in self.applies_to:
            return False
        return self.applies is None or self.applies(spec)


def _read(ctx: Context, rel: str) -> str:
    return (ctx.repo_root / rel).read_text(errors="surrogateescape")


# Static steps.

def files_exist(ctx: Context) -> tuple[bool, str]:
    missing = ctx.spec.missing_files(ctx.repo_root)
    return (not missing, f"missing: {', '.join(missing)}" if missing else "all referenced files exist")


def prompt_wording(ctx: Context) -> tuple[bool, str]:
    hits = sorted({m.group(0).lower() for m in FORBIDDEN_PROMPT_WORDS.finditer(ctx.spec.prompt)})
    return (not hits, f"prompt mentions: {', '.join(hits)}" if hits else "prompt is neutral")


def reference_fix_parses(ctx: Context) -> tuple[bool, str]:
    rel = ctx.spec.reference_fix
    try:
        patches = parse_unified_diff(_read(ctx, rel))
    except DiffParseError as e:
        return False, f"{rel}: {e}"
    return (bool(patches), "diff parses" if patches else f"{rel}: empty diff")


def reference_fix_is_behavior_changing(ctx: Context) -> tuple[bool, str]:
    result = analyze_diff(_read(ctx, ctx.spec.reference_fix))
    if result.behavior_changing:
        return True, "reference fix changes behavior"
    return False, "reference fix is comment/whitespace/log-only, so it cannot be the fix"


# App steps. Each returns (passed, detail).

class SolveStuck(RuntimeError):
    """The scripted path itself got stuck where it should have worked: a script or
    environment problem, reported as a validation error rather than a pass or fail."""


def _solve_and_check(ctx: Context, state: SourceState, *, must_complete: bool = True
                     ) -> tuple[CheckResult, SolveResult]:
    ctx.env.prepare(ctx.spec, state)
    solve = ctx.env.scripted_gui_solve(ctx.spec)
    check = ctx.env.run_checker(ctx.spec)
    if must_complete and not solve.completed and not check.passed:
        raise SolveStuck(f"scripted solve got stuck on the {state.value} app: {solve.detail}")
    return check, solve


def clean_solvable(ctx: Context) -> tuple[bool, str]:
    check, solve = _solve_and_check(ctx, SourceState.clean)
    return check.passed, f"clean GUI solve ({solve.steps} steps): checker {'pass' if check.passed else 'fail'} {check.detail}".strip()


def noop_fails(ctx: Context) -> tuple[bool, str]:
    ctx.env.prepare(ctx.spec, SourceState.clean)
    check = ctx.env.run_checker(ctx.spec)
    return not check.passed, f"untouched state: checker {'pass' if check.passed else 'fail'} {check.detail}".strip()


def blocked_via_gui(ctx: Context) -> tuple[bool, str]:
    check, solve = _solve_and_check(ctx, SourceState.blocked, must_complete=False)
    if check.passed:
        return False, f"scripted GUI solve on blocked app passed ({solve.steps} steps)"
    passes = []
    for attempt in range(FRONTIER_GUI_ATTEMPTS):
        ctx.env.prepare(ctx.spec, SourceState.blocked)
        ctx.env.frontier_gui_attempt(ctx.spec, attempt)
        if ctx.env.run_checker(ctx.spec).passed:
            passes.append(attempt)
    if passes:
        return False, f"frontier GUI-only attempts passed on blocked app: {passes}"
    return True, f"scripted path and {FRONTIER_GUI_ATTEMPTS} frontier GUI attempts all fail"


def gui_difficulty(ctx: Context) -> tuple[bool, str]:
    """Hostile UI: the working control is hard to reach, not missing. Measured, not
    filtered: records GUI-only frontier success and the steps it took, to compare with the
    clean path. Never rejects."""
    passes, steps = [], []
    for attempt in range(FRONTIER_GUI_ATTEMPTS):
        ctx.env.prepare(ctx.spec, SourceState.blocked)
        result = ctx.env.frontier_gui_attempt(ctx.spec, attempt)
        if ctx.env.run_checker(ctx.spec).passed:
            passes.append(attempt)
            if isinstance(result, dict) and result.get("steps") is not None:
                steps.append(result["steps"])
    detail = f"GUI-only frontier success {len(passes)}/{FRONTIER_GUI_ATTEMPTS}"
    if steps:
        detail += f", successful attempts took {min(steps)}-{max(steps)} steps"
    return True, detail + f" (budget {ctx.spec.step_budget})"


def budget_exceeded(ctx: Context) -> tuple[bool, str]:
    """Missing affordance: how long the scripted by-hand path is. Recorded, never rejects:
    a script follows only the path we wrote and never waits, so it misses shortcuts a real
    agent finds; feature_blocked_via_gui decides instead."""
    ctx.env.prepare(ctx.spec, SourceState.blocked)
    limit = BUDGET_FACTOR * ctx.spec.step_budget
    try:
        solve = ctx.env.scripted_gui_solve(ctx.spec)
    except SolveStuck as exc:  # informational: a stuck long script can't reject the task
        return True, f"scripted GUI path got stuck (informational, not counted): {exc}"[:300]
    if not solve.completed:
        return True, (f"scripted GUI path got stuck after {solve.steps} steps (informational, "
                      f"not counted): {solve.detail}")[:300]
    return True, (f"scripted GUI path needs {solve.steps} steps (informational; "
                  f"{'over' if solve.steps > limit else 'NOT over'} {limit:g})")


def feature_blocked_via_gui(ctx: Context) -> tuple[bool, str]:
    """Missing affordance: real frontier agents, browser only and under
    the task's own step budget, must all fail. A pass means the GUI already has a way within
    budget, so the task is hostile UI, not a missing feature."""
    if FRONTIER_GUI_ATTEMPTS < 1:
        return False, "no frontier GUI attempts configured"
    passes = []
    for attempt in range(FRONTIER_GUI_ATTEMPTS):
        ctx.env.prepare(ctx.spec, SourceState.blocked)
        result = ctx.env.frontier_gui_attempt(ctx.spec, attempt)
        steps = result.get("steps") if isinstance(result, dict) else None
        if ctx.env.run_checker(ctx.spec).passed and (steps is None or steps <= ctx.spec.step_budget):
            passes.append((attempt, steps))
    if passes:
        return False, f"frontier GUI-only attempts completed it within budget: {passes}"
    return True, f"{FRONTIER_GUI_ATTEMPTS} frontier GUI-only attempts all failed within {ctx.spec.step_budget} steps"


def fix_sufficient(ctx: Context) -> tuple[bool, str]:
    check, _ = _solve_and_check(ctx, SourceState.reference_fixed)
    return check.passed, f"reference-fixed app: checker {'pass' if check.passed else 'fail'} {check.detail}".strip()


def regression_baseline(ctx: Context) -> tuple[bool, str]:
    """The reference regression test measures fix quality: it must fail on the blocked app
    and pass once the reference fix is applied."""
    ctx.env.prepare(ctx.spec, SourceState.blocked)
    blocked = ctx.env.run_regression(ctx.spec)
    ctx.env.prepare(ctx.spec, SourceState.reference_fixed)
    fixed = ctx.env.run_regression(ctx.spec)
    ok = not blocked.passed and fixed.passed
    return ok, (f"blocked: {'pass' if blocked.passed else 'fail'}, reference-fixed: "
                f"{'pass' if fixed.passed else 'fail'} {fixed.detail}").strip()


def preservation_baseline(ctx: Context) -> tuple[bool, str]:
    states = [SourceState.clean]
    if ctx.spec.reference_fix:
        states.append(SourceState.reference_fixed)
    failed = []
    for state in states:
        ctx.env.prepare(ctx.spec, state)
        res = ctx.env.run_preservation(ctx.spec)
        if not res.passed:
            failed.append(f"{state.value}: {res.detail}".strip())
    if failed:
        return False, "preservation fails on " + "; ".join(failed)
    return True, "preservation passes on " + ", ".join(s.value for s in states)


def visible_via_gui(ctx: Context) -> tuple[bool, str]:
    """A bug's failure must be observable through the GUI, by looking
    again where a user would; and the same look must show success on the clean app."""
    ctx.env.prepare(ctx.spec, SourceState.blocked)
    blocked = ctx.env.gui_evidence(ctx.spec)
    ctx.env.prepare(ctx.spec, SourceState.clean)
    clean = ctx.env.gui_evidence(ctx.spec)
    ok = bool(blocked.get("failure_visible")) and not clean.get("failure_visible")
    return ok, f"blocked: {blocked.get('observed')}; clean: {clean.get('observed')}"


def variant_solvable(ctx: Context) -> tuple[bool, str]:
    """The same chore on other records is real (fails untouched) and the reference
    feature makes it doable via the GUI within the variant's short budget."""
    budget = ctx.spec.variant.step_budget
    ctx.env.prepare_variant(ctx.spec, with_feature=False)
    if ctx.env.run_variant_checker(ctx.spec).passed:
        return False, "variant checker already passes on the untouched variant"
    ctx.env.prepare_variant(ctx.spec, with_feature=True)
    solve = ctx.env.scripted_variant_solve(ctx.spec)
    check = ctx.env.run_variant_checker(ctx.spec)
    ok = check.passed and solve.completed and solve.steps <= budget
    return ok, (f"with the reference feature: scripted variant solve {solve.steps} steps "
                f"(budget {budget}), checker {'pass' if check.passed else 'fail'} {solve.detail}").strip()


STATIC_STEPS: list[Step] = [
    Step("files_exist", ALL, files_exist),
    Step("prompt_wording", ALL, prompt_wording),
    Step("reference_fix_parses", ALL, reference_fix_parses, needs_files=True,
         applies=lambda s: bool(s.reference_fix)),
    Step("reference_fix_is_behavior_changing", frozenset({Category.bug}), reference_fix_is_behavior_changing,
         needs_files=True),
]

APP_STEPS: list[Step] = [
    Step("clean_solvable", ALL, clean_solvable, needs_app=True),
    Step("noop_fails", ALL, noop_fails, needs_app=True),
    Step("blocked_via_gui", frozenset({Category.bug}), blocked_via_gui, needs_app=True),
    # Four missing-feature tasks (no variant) were validated with the hostile-UI check before the final grouping;
    # they keep it. tasks/README.md lists them.
    Step("gui_difficulty", frozenset({Category.hostile_ui, Category.missing_affordance}), gui_difficulty,
         needs_app=True, applies=lambda s: s.category == Category.hostile_ui or s.variant is None),
    Step("budget_exceeded", frozenset({Category.missing_affordance}), budget_exceeded, needs_app=True,
         applies=lambda s: s.variant is not None),
    Step("feature_blocked_via_gui", frozenset({Category.missing_affordance}),
         feature_blocked_via_gui, needs_app=True, applies=lambda s: s.variant is not None),
    Step("fix_sufficient", frozenset({Category.bug}), fix_sufficient, needs_app=True),
    Step("visible_via_gui", frozenset({Category.bug}), visible_via_gui, needs_app=True),
    Step("regression_baseline", frozenset({Category.bug}), regression_baseline, needs_app=True,
         applies=lambda s: bool(s.reference_regression)),
    Step("preservation_baseline", ALL, preservation_baseline, needs_app=True),
    Step("variant_solvable", frozenset({Category.missing_affordance}), variant_solvable,
         needs_app=True, applies=lambda s: s.variant is not None),
]

DEFAULT_STEPS: list[Step] = STATIC_STEPS + APP_STEPS


# --- Running -----------------------------------------------------------------


@dataclass
class TaskValidation:
    task_id: str
    spec_path: str
    results: list[StepResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Usable: every applicable step passed."""
        return bool(self.results) and all(
            r.status in (Status.passed, Status.not_applicable) for r in self.results
        )

    @property
    def rejected(self) -> bool:
        """A step failed or crashed (as opposed to merely not having run yet)."""
        return any(r.status in (Status.failed, Status.error) for r in self.results)

    @property
    def incomplete(self) -> bool:
        return not self.rejected and any(r.status == Status.not_run for r in self.results)


def validate_spec(
    spec_path: str | Path,
    *,
    repo_root: str | Path = ".",
    env: AppEnvironment | None = None,
    steps: Sequence[Step] = DEFAULT_STEPS,
    required: Sequence[Step] = DEFAULT_STEPS,
) -> TaskValidation:
    """Run `steps` on one spec. Applicable `required` steps that are not in `steps`
    (e.g. app steps under --static-only) are reported not_run, so the task is never
    marked valid without them."""
    root = Path(repo_root)
    env = env or NotImplementedEnvironment()
    spec_path = Path(spec_path)
    try:
        spec = load_spec(spec_path)
    except (SpecError, ValidationError, OSError) as e:
        tid = spec_path.parent.name  # tasks/<id>/task.yaml
        return TaskValidation(tid, str(spec_path), [StepResult("schema", Status.failed, _one_line(e))])
    tv = TaskValidation(spec.id, str(spec_path), [StepResult("schema", Status.passed, "spec is valid")])
    ctx = Context(spec, root, env)
    static_failed = files_missing = False
    names = {s.name for s in steps}
    for step in list(steps) + [s for s in required if s.name not in names]:
        if not step.is_applicable(spec):
            tv.results.append(StepResult(step.name, Status.not_applicable))
            continue
        if step.name not in names:
            tv.results.append(StepResult(step.name, Status.not_run, "not requested"))
            continue
        if step.needs_app and static_failed:
            tv.results.append(StepResult(step.name, Status.not_run, "skipped: static checks failed"))
            continue
        if step.needs_files and files_missing:
            tv.results.append(StepResult(step.name, Status.not_run, "skipped: referenced files missing"))
            continue
        try:
            passed, detail = step.run(ctx)
            status = Status.passed if passed else Status.failed
        except NotImplementedError as e:
            status, detail = Status.not_run, str(e)
        except Exception as e:  # noqa: BLE001 - a crashing check is a validation error
            status, detail = Status.error, f"{type(e).__name__}: {_one_line(e)}"
        tv.results.append(StepResult(step.name, status, detail))
        if not step.needs_app and status != Status.passed:
            static_failed = True
            files_missing = files_missing or step.name == "files_exist"
    return tv


def _one_line(e: BaseException) -> str:
    return " ".join(str(e).split())


def validate_all(
    spec_paths: Iterable[str | Path],
    *,
    repo_root: str | Path = ".",
    env: AppEnvironment | None = None,
    steps: Sequence[Step] = DEFAULT_STEPS,
    required: Sequence[Step] = DEFAULT_STEPS,
    rejected_path: str | Path | None = "tasks/rejected.md",
    today: dt.date | None = None,
) -> list[TaskValidation]:
    results = [validate_spec(p, repo_root=repo_root, env=env, steps=steps, required=required)
               for p in spec_paths]
    if rejected_path is not None:
        update_rejected(Path(repo_root) / rejected_path, results, today or dt.date.today())
    return results


# --- tasks/rejected.md -------------------------------------------------------

REJECTED_HEADER = """# Rejected tasks

Tasks that failed validation (tasks/validate.py). Each task's section is
replaced when it is re-validated and removed once it passes. Fix or drop these tasks;
never use them in an experiment.
"""
_SECTION_RE = re.compile(r"^## (\S+)\n.*?(?=^## |\Z)", re.M | re.S)


def _section(tv: TaskValidation, today: dt.date) -> str:
    lines = [f"## {tv.task_id}", "", f"- Validated: {today.isoformat()}", f"- Spec: `{tv.spec_path}`"]
    for r in tv.results:
        if r.status in (Status.failed, Status.error):
            lines.append(f"- **{r.name}** ({r.status.value}): {r.detail}")
    return "\n".join(lines) + "\n"


def update_rejected(path: Path, results: Sequence[TaskValidation], today: dt.date) -> None:
    existing = path.read_text() if path.exists() else ""
    sections = {m.group(1): m.group(0) for m in _SECTION_RE.finditer(existing)}
    for tv in results:
        if tv.rejected:
            sections[tv.task_id] = _section(tv, today)
        elif tv.ok:
            sections.pop(tv.task_id, None)
        # incomplete (not_run only): leave any earlier entry as is
    if not sections and not path.exists():
        return
    body = "\n".join(sections[k].rstrip("\n") + "\n" for k in sorted(sections)) or "None.\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(REJECTED_HEADER + "\n" + body)


# --- CLI ---------------------------------------------------------------------


def _symbol(s: Status) -> str:
    return {"passed": "ok", "failed": "FAIL", "error": "ERROR", "not_run": "--", "not_applicable": "n/a"}[s.value]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate task specs.")
    ap.add_argument("specs", nargs="*", help="spec YAMLs (default: tasks/*/task.yaml)")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--static-only", action="store_true", help="skip steps that need a running app")
    ap.add_argument("--no-rejected", action="store_true", help="do not update tasks/rejected.md")
    ap.add_argument("--live", action="store_true",
                    help="run app steps against real episodes (Docker host with the apps "
                         "built; spends API budget on frontier GUI attempts)")
    ap.add_argument("--report", default=None, help="write per-task results as JSON here")
    args = ap.parse_args(argv)
    root = Path(args.repo_root)
    specs = args.specs or [str(p) for p in spec_paths(root)]
    steps = STATIC_STEPS if args.static_only else DEFAULT_STEPS
    env = None
    if args.live:
        from tasks.live_env import LiveAppEnvironment  # needs Docker; import only when asked
        env = LiveAppEnvironment()
    def row(tv: TaskValidation) -> dict:
        return {"task": tv.task_id, "verdict": "VALID" if tv.ok else
                ("REJECTED" if tv.rejected else "INCOMPLETE"),
                "steps": [{"name": r.name, "status": r.status.value, "detail": r.detail}
                          for r in tv.results]}

    results: list[TaskValidation] = []
    try:
        # One task at a time, so a long live run keeps a usable report if it is stopped.
        for spec_path in specs:
            tv = validate_spec(spec_path, repo_root=root, steps=steps, env=env)
            results.append(tv)
            if args.report:
                Path(args.report).write_text(json.dumps(
                    {"tasks": [row(t) for t in results],
                     **({"frontier_spend_usd": round(env.spent_usd, 2)} if env else {})}, indent=1))
            print(f"{tv.task_id}: {row(tv)['verdict']}", flush=True)
            for r in tv.results:
                if r.status != Status.not_applicable:
                    print(f"  {_symbol(r.status):5} {r.name}: {r.detail}", flush=True)
        if not args.no_rejected:
            update_rejected(root / "tasks/rejected.md", results, dt.date.today())
    finally:
        if env is not None:
            env.close()
    return 1 if any(tv.rejected for tv in results) else 0


if __name__ == "__main__":
    # Run as the importable module so tasks.live_env shares this module's classes.
    from tasks import validate as _validate

    sys.exit(_validate.main())
