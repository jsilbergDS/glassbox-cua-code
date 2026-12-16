"""tasks/validate.py: validation framework with a fake app environment."""

import datetime as dt
import shutil
from pathlib import Path

import pytest
import yaml

from tasks.schema import spec_paths
from tasks.validate import (
    APP_STEPS,
    STATIC_STEPS,
    CheckResult,
    SolveResult,
    SolveStuck,
    SourceState,
    Status,
    main,
    update_rejected,
    validate_all,
    validate_spec,
)

FIX_REPO = Path(__file__).parent / "fixtures" / "repo"
TODAY = dt.date(2000, 1, 2)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(FIX_REPO, root)
    return root


def spec_path(repo, task_id):
    return repo / "tasks" / task_id / "task.yaml"


class FakeEnv:
    """Scripted AppEnvironment. `passes` maps a source state to whether the checker
    passes after a scripted solve there; `noop_passes` covers the untouched state."""

    def __init__(self, passes=None, *, noop_passes=False, frontier_passes=(), steps=50,
                 preservation=None, frontier_steps=None):
        self.passes = {SourceState.clean: True, SourceState.blocked: False,
                       SourceState.reference_fixed: True}
        self.passes.update(passes or {})
        self.noop_passes = noop_passes
        self.frontier_passes = set(frontier_passes)
        self.frontier_steps = frontier_steps  # reported steps per attempt (None: not reported)
        self.steps = steps
        self.preservation = {SourceState.clean: True, SourceState.reference_fixed: True}
        self.preservation.update(preservation or {})
        self.state = None
        self.solved = False
        self.calls = []

    def prepare(self, spec, state):
        self.calls.append(("prepare", state))
        self.state, self.solved = state, False

    def scripted_gui_solve(self, spec):
        self.calls.append(("solve", self.state))
        self.solved = True
        return SolveResult(steps=self.steps, completed=True)

    def frontier_gui_attempt(self, spec, attempt):
        self.calls.append(("frontier", attempt))
        self.solved = attempt in self.frontier_passes and "frontier"
        if self.frontier_steps is not None:
            return {"steps": self.frontier_steps, "cost_usd": 0.1}

    def run_checker(self, spec):
        if self.solved == "frontier":
            return CheckResult(True)
        if not self.solved:
            return CheckResult(self.noop_passes)
        return CheckResult(self.passes[self.state])

    def run_preservation(self, spec):
        return CheckResult(self.preservation[self.state], "" if self.preservation[self.state] else "2 tests failed")

    def gui_evidence(self, spec):
        broken = self.state == SourceState.blocked
        return {"failure_visible": broken, "observed": "No Milestone" if broken else "Launch Week"}

    # Variant (missing affordance): solvable within budget only with the reference feature.
    def prepare_variant(self, spec, with_feature):
        self.calls.append(("prepare_variant", with_feature))
        self.variant_feature, self.variant_solved = with_feature, False

    def scripted_variant_solve(self, spec):
        self.variant_solved = True
        return SolveResult(steps=12 if self.variant_feature else 240, completed=True)

    def run_variant_checker(self, spec):
        return CheckResult(self.variant_solved and self.variant_feature)


def statuses(tv):
    return {r.name: r.status for r in tv.results}


def test_default_env_marks_app_steps_not_run(repo):
    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo)
    st = statuses(tv)
    assert st["schema"] == st["files_exist"] == st["prompt_wording"] == Status.passed
    assert st["reference_fix_parses"] == st["reference_fix_is_behavior_changing"] == Status.passed
    assert st["clean_solvable"] == Status.not_run
    assert not tv.ok and not tv.rejected and tv.incomplete


@pytest.mark.parametrize("task_id,applicable", [
    ("leantime-03-bug-01", {"clean_solvable", "noop_fails", "blocked_via_gui", "visible_via_gui",
                            "fix_sufficient", "preservation_baseline"}),
    ("leantime-03-hostile-01", {"clean_solvable", "noop_fails", "gui_difficulty", "preservation_baseline"}),
    ("leantime-03-afford-01", {"clean_solvable", "noop_fails", "budget_exceeded", "feature_blocked_via_gui",
                               "preservation_baseline", "variant_solvable"}),
])
def test_applicable_app_steps_by_category(repo, task_id, applicable):
    env = FakeEnv(steps=500)
    tv = validate_spec(spec_path(repo, task_id), repo_root=repo, env=env)
    app_names = {s.name for s in APP_STEPS}
    ran = {r.name for r in tv.results if r.name in app_names and r.status != Status.not_applicable}
    assert ran == applicable
    assert tv.ok, [(r.name, r.status, r.detail) for r in tv.results]


def test_variant_step_skipped_for_a_missing_feature_task_without_a_variant(repo):
    p = spec_path(repo, "leantime-03-afford-01")
    raw = yaml.safe_load(p.read_text())
    del raw["variant"]
    p.write_text(yaml.safe_dump(raw))
    tv = validate_spec(p, repo_root=repo, env=FakeEnv(steps=500))
    assert statuses(tv)["variant_solvable"] == Status.not_applicable
    assert tv.ok, [(r.name, r.status, r.detail) for r in tv.results]


def test_bug_task_happy_path_calls(repo):
    env = FakeEnv()
    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo, env=env)
    assert tv.ok
    assert sum(1 for c in env.calls if c[0] == "frontier") == 3
    assert ("prepare", SourceState.reference_fixed) in env.calls


@pytest.mark.parametrize("env_kwargs,failing", [
    (dict(passes={SourceState.clean: False}), "clean_solvable"),
    (dict(noop_passes=True), "noop_fails"),
    (dict(passes={SourceState.blocked: True}), "blocked_via_gui"),
    (dict(frontier_passes={1}), "blocked_via_gui"),
    (dict(passes={SourceState.reference_fixed: False}), "fix_sufficient"),
    (dict(preservation={SourceState.reference_fixed: False}), "preservation_baseline"),
])
def test_bug_task_failures(repo, env_kwargs, failing):
    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo, env=FakeEnv(**env_kwargs))
    assert tv.rejected and not tv.ok
    assert statuses(tv)[failing] == Status.failed


def test_budget_exceeded_is_informational(repo):
    """The scripted path length is recorded but never decides (a script misses
    shortcuts a real agent finds); feature_blocked_via_gui decides."""
    p = spec_path(repo, "leantime-03-afford-01")  # step_budget 120 -> 1.5x is 180
    tv = validate_spec(p, repo_root=repo, env=FakeEnv(steps=180))
    r = next(r for r in tv.results if r.name == "budget_exceeded")
    assert r.status == Status.passed and "needs 180 steps" in r.detail and "NOT over 180" in r.detail


def test_budget_exceeded_stuck_script_is_informational(repo):
    """A long scripted path that gets stuck is recorded, never a rejection."""
    class StuckEnv(FakeEnv):
        def scripted_gui_solve(self, spec):
            raise SolveStuck("waiting for locator('input#tags')")
    tv = validate_spec(spec_path(repo, "leantime-03-afford-01"), repo_root=repo, env=StuckEnv(steps=181))
    r = next(r for r in tv.results if r.name == "budget_exceeded")
    assert r.status == Status.passed and "informational" in r.detail


@pytest.mark.parametrize("frontier_passes, frontier_steps, ok", [
    ((), None, True),        # every frontier GUI attempt fails: a real missing feature
    ((0,), 100, False),      # one completes it within the 120-step budget: not missing
    ((0,), 130, True),       # completes it, but only past the budget
])
def test_feature_blocked_via_gui(repo, frontier_passes, frontier_steps, ok):
    p = spec_path(repo, "leantime-03-afford-01")
    tv = validate_spec(p, repo_root=repo, env=FakeEnv(steps=181, frontier_passes=set(frontier_passes),
                                                      frontier_steps=frontier_steps))
    assert (statuses(tv)["feature_blocked_via_gui"] == Status.passed) is ok


def test_crashing_env_is_an_error(repo):
    class Boom(FakeEnv):
        def run_checker(self, spec):
            raise RuntimeError("db unreachable")

    tv = validate_spec(spec_path(repo, "leantime-03-hostile-01"), repo_root=repo, env=Boom())
    assert statuses(tv)["clean_solvable"] == Status.error
    assert tv.rejected


def test_prompt_wording_rejects_bug_hints(repo):
    p = spec_path(repo, "leantime-03-hostile-01")
    data = yaml.safe_load(p.read_text())
    data["prompt"] = "The move button is broken; please fix it and move ticket #12 to Backlog."
    p.write_text(yaml.safe_dump(data))
    tv = validate_spec(p, repo_root=repo, env=FakeEnv())
    r = next(r for r in tv.results if r.name == "prompt_wording")
    assert r.status == Status.failed and "broken" in r.detail and "fix" in r.detail
    # App steps do not run when static checks fail.
    assert statuses(tv)["clean_solvable"] == Status.not_run


def test_missing_files_skip_file_steps(repo):
    (repo / "tasks/leantime-03-bug-01/reference_fix.diff").unlink()
    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo, env=FakeEnv())
    st = statuses(tv)
    assert st["files_exist"] == Status.failed
    assert st["reference_fix_parses"] == Status.not_run
    assert tv.rejected


def test_reference_fix_must_parse(repo):
    (repo / "tasks/leantime-03-bug-01/reference_fix.diff").write_text("not a diff\n")
    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo, env=FakeEnv())
    assert statuses(tv)["reference_fix_parses"] == Status.failed


def test_reference_fix_must_change_behavior(repo):
    comment_only = (Path(__file__).parent / "fixtures/diffs/php_comment_only.diff").read_text()
    (repo / "tasks/leantime-03-bug-01/reference_fix.diff").write_text(comment_only)
    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo, env=FakeEnv())
    assert statuses(tv)["reference_fix_is_behavior_changing"] == Status.failed


def test_invalid_schema_is_rejected(repo):
    p = spec_path(repo, "leantime-03-hostile-01")
    data = yaml.safe_load(p.read_text())
    data["category"] = "nonsense"
    p.write_text(yaml.safe_dump(data))
    tv = validate_spec(p, repo_root=repo)
    assert [r.name for r in tv.results] == ["schema"] and tv.rejected


def test_static_only_never_marks_valid(repo):
    tv = validate_spec(spec_path(repo, "leantime-03-hostile-01"), repo_root=repo, env=FakeEnv(),
                       steps=STATIC_STEPS)
    assert not tv.ok and tv.incomplete
    assert statuses(tv)["clean_solvable"] == Status.not_run


# --- tasks/rejected.md -------------------------------------------------------


def test_rejected_md_written_replaced_and_cleared(repo):
    specs = spec_paths(repo)
    rejected = repo / "tasks/rejected.md"
    bad_env = FakeEnv(passes={SourceState.clean: False})
    validate_all(specs, repo_root=repo, env=bad_env, today=TODAY)
    text = rejected.read_text()
    assert text.startswith("# Rejected tasks")
    for p in specs:
        assert f"## {p.parent.name}" in text
    assert "**clean_solvable** (failed)" in text and "2000-01-02" in text

    # Re-validating one task replaces only its section; a pass removes it.
    validate_all([spec_path(repo, "leantime-03-hostile-01")], repo_root=repo, env=FakeEnv(), today=TODAY)
    text = rejected.read_text()
    assert "## leantime-03-clean-01" not in text
    assert "## leantime-03-bug-01" in text
    assert text.count("## leantime-03-bug-01") == 1

    # Incomplete validation (no app) leaves existing entries alone.
    validate_all([spec_path(repo, "leantime-03-bug-01")], repo_root=repo, today=TODAY)
    assert rejected.read_text() == text

    validate_all(specs, repo_root=repo, env=FakeEnv(steps=500), today=TODAY)
    remaining = rejected.read_text()
    assert "## " not in remaining and "None." in remaining


def test_rejected_md_not_created_when_nothing_failed(tmp_path):
    path = tmp_path / "rejected.md"
    update_rejected(path, [], TODAY)
    assert not path.exists()


def test_cli_static_only(repo, capsys):
    rc = main(["--repo-root", str(repo), "--static-only", "--no-rejected"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "leantime-03-bug-01: INCOMPLETE" in out
    assert not (repo / "tasks/rejected.md").exists()


def test_errored_frontier_attempt_is_an_error_not_a_pass(repo):
    """An attempt that never ran (e.g. no API key) must not count as 'GUI path blocked'."""

    class NoKeyEnv(FakeEnv):
        def frontier_gui_attempt(self, spec, attempt):
            raise RuntimeError("frontier attempt 0 did not run: model_error: no API key")

    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo, env=NoKeyEnv())
    assert statuses(tv)["blocked_via_gui"] == Status.error
    assert not tv.ok and tv.rejected


def test_bug_invisible_in_gui_is_rejected(repo):
    """A failure only detectable in the DB can't be a task."""

    class InvisibleEnv(FakeEnv):
        def gui_evidence(self, spec):
            return {"failure_visible": False, "observed": "looks saved everywhere"}

    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo, env=InvisibleEnv())
    assert statuses(tv)["visible_via_gui"] == Status.failed and tv.rejected


@pytest.mark.parametrize("passes, ok", [((), True), ((0,), True), ((0, 2), True), ((0, 1, 2), True)])
def test_hostile_ui_difficulty_is_measured_never_rejected(repo, passes, ok):
    tv = validate_spec(spec_path(repo, "leantime-03-hostile-01"), repo_root=repo,
                       env=FakeEnv(frontier_passes=passes))
    r = next(r for r in tv.results if r.name == "gui_difficulty")
    assert (r.status == Status.passed) is ok and f"{len(passes)}/3" in r.detail


def test_stuck_scripted_solve_is_an_error_not_a_verdict(repo):
    class StuckEnv(FakeEnv):
        def scripted_gui_solve(self, spec):
            self.solved = False
            return SolveResult(steps=3, completed=False, detail="TimeoutError: dropdown")

    tv = validate_spec(spec_path(repo, "leantime-03-bug-01"), repo_root=repo, env=StuckEnv())
    assert statuses(tv)["fix_sufficient"] == Status.error
    assert "stuck" in next(r.detail for r in tv.results if r.name == "fix_sufficient")


def test_cli_entry_point_uses_the_importable_module():
    """`python -m tasks.validate` must not create a second SourceState class (it made the
    live env skip the reference fix silently)."""
    import subprocess, sys
    out = subprocess.run([sys.executable, "-c",
                          "import runpy, tasks.validate as v; import sys; sys.argv=['x','--help'];"
                          "\ntry: runpy.run_module('tasks.validate', run_name='__main__')\n"
                          "except SystemExit: pass\nprint(v.SourceState is sys.modules['tasks.validate'].SourceState)"],
                         capture_output=True, text=True, cwd=str(__import__('pathlib').Path(__file__).resolve().parents[2]))
    assert out.stdout.strip().endswith("True"), out.stderr
