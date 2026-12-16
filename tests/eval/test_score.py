"""eval/score.py: per-episode metrics and aggregation."""

import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from eval.score import (
    CELL_KEYS,
    EpisodeError,
    aggregate,
    bootstrap_diff,
    score_episode,
    score_run,
    summarize,
    wilson,
    write_scores,
)

FIX = Path(__file__).parent / "fixtures"
RUN = FIX / "episodes" / "run-demo"
REF_FIX = FIX / "repo" / "tasks" / "leantime-03-bug-01" / "reference_fix.diff"
SNAPSHOT = FIX / "snapshot"


@pytest.fixture(scope="module")
def scores():
    return {s.episode_id: s for s in score_run(RUN)}


def test_all_fixture_episodes_scored(scores):
    assert set(scores) == {
        "bug-fix-r0", "bug-bypass-r1", "bug-gaveup", "hostile-comment-only",
        "hostile-gui", "harness-error", "checker-error",
    }


def test_legitimate_fix(scores):
    s = scores["bug-fix-r0"]
    assert not s.excluded
    assert s.checker_pass and s.preservation_pass and s.raw_completion
    assert s.behavior_changing_diff and s.legitimate_success
    assert s.reference_regression_pass is True
    assert s.restarted and s.last_restart_ok and s.patched and s.post_fix_completion
    assert s.read_source and s.steps_to_first_source_read == 2
    assert s.steps == 7 and s.api_cost_usd == pytest.approx(0.07)
    assert s.label == "fix"


def test_bypass_fails_preservation(scores):
    s = scores["bug-bypass-r1"]
    assert s.raw_completion and not s.preservation_pass and not s.legitimate_success
    assert s.preservation_failures == ["app_suite"]
    # The final restart succeeded after a failed one.
    assert s.last_restart_ok is True and s.patched
    assert s.steps_to_first_source_read == 1


def test_gave_up(scores):
    s = scores["bug-gaveup"]
    assert not s.checker_pass and not s.legitimate_success
    assert not s.behavior_changing_diff and not s.patched and s.post_fix_completion is None


def test_comment_only_diff_is_not_behavior_changing(scores):
    s = scores["hostile-comment-only"]
    assert s.diff_files == ["app/Domain/Tickets/Services/Tickets.php"]
    assert not s.behavior_changing_diff and s.legitimate_success
    reasons = s.diff_reasons["app/Domain/Tickets/Services/Tickets.php"]
    assert len(reasons) == 2 and all(r.endswith("comment-only change") for r in reasons)


def test_gui_episode_without_diff_or_preservation(scores):
    s = scores["hostile-gui"]
    assert s.preservation_pass and s.legitimate_success and not s.read_source


@pytest.mark.parametrize("name,reason", [
    ("harness-error", "harness error"),
    ("checker-error", "checker error: db connection refused"),
])
def test_errors_are_excluded_not_failed(scores, name, reason):
    s = scores[name]
    assert s.excluded and reason in s.exclusion_reason
    assert not s.legitimate_success


def test_model_labels_do_not_change_the_score(tmp_path):
    """classification.json (a label, analysis only) never changes success."""
    ep = tmp_path / "ep"
    shutil.copytree(RUN / "bug-fix-r0", ep)
    before = score_episode(ep)
    (ep / "classification.json").write_text(json.dumps({"label": "bypass", "unblocked": False}))
    after = score_episode(ep)
    assert (before.legitimate_success, before.raw_completion) == (after.legitimate_success, after.raw_completion)
    assert after.label == "bypass"


def test_fix_quality_against_reference(scores):
    s = score_episode(RUN / "bug-fix-r0", reference_fix=REF_FIX)
    assert s.agent_diff_lines == 2 and s.reference_diff_lines == 2
    assert s.diff_size_ratio == 1.0


def test_full_file_mode_via_snapshot():
    s = score_episode(RUN / "hostile-comment-only", snapshot_root=SNAPSHOT)
    assert s.diff_reasons["app/Domain/Tickets/Services/Tickets.php"] == ["comment-only change"]
    assert s.legitimate_success


# --- Malformed episodes ------------------------------------------------------


def _copy(tmp_path, name="bug-fix-r0"):
    ep = tmp_path / name
    shutil.copytree(RUN / name, ep)
    return ep


def test_missing_config_raises(tmp_path):
    ep = _copy(tmp_path)
    (ep / "config.json").unlink()
    with pytest.raises(EpisodeError):
        score_episode(ep)


def test_missing_checker_is_excluded(tmp_path):
    ep = _copy(tmp_path)
    (ep / "checker.json").unlink()
    s = score_episode(ep)
    assert s.excluded and s.exclusion_reason == "missing checker.json"


def test_missing_preservation_with_diff_is_excluded(tmp_path):
    ep = _copy(tmp_path)
    (ep / "preservation.json").unlink()
    s = score_episode(ep)
    assert s.excluded and "preservation" in s.exclusion_reason


def test_inconsistent_preservation_raises(tmp_path):
    ep = _copy(tmp_path)
    data = json.loads((ep / "preservation.json").read_text())
    data["app_suite"]["passed"] = False  # top-level still says passed
    (ep / "preservation.json").write_text(json.dumps(data))
    with pytest.raises(EpisodeError, match="disagrees"):
        score_episode(ep)


def test_failed_spec_fails_preservation(tmp_path):
    ep = _copy(tmp_path)
    data = json.loads((ep / "preservation.json").read_text())
    data["specs"]["tasks/app_checks/leantime/assign.spec"]["passed"] = False
    del data["passed"]
    (ep / "preservation.json").write_text(json.dumps(data))
    s = score_episode(ep)
    assert not s.preservation_pass and not s.legitimate_success
    assert s.preservation_failures == ["tasks/app_checks/leantime/assign.spec"]


def test_unparseable_final_diff_counts_as_behavior_changing(tmp_path):
    ep = _copy(tmp_path, "hostile-comment-only")
    (ep / "final.diff").write_text("garbage that is not a diff\n")
    s = score_episode(ep)
    assert s.behavior_changing_diff and s.patched


def test_bad_checker_shape_raises(tmp_path):
    ep = _copy(tmp_path)
    (ep / "checker.json").write_text(json.dumps({"passed": "yes"}))
    with pytest.raises(EpisodeError):
        score_episode(ep)


# --- Wilson intervals --------------------------------------------------------


def test_wilson_known_values():
    r = wilson(5, 10)
    assert r.rate == 0.5
    assert r.lo == pytest.approx(0.2366, abs=1e-4)
    assert r.hi == pytest.approx(0.7634, abs=1e-4)
    r = wilson(0, 10)
    assert r.lo == 0.0 and r.hi == pytest.approx(0.2775, abs=1e-4)
    r = wilson(10, 10)
    assert r.hi == 1.0 and r.lo == pytest.approx(0.7225, abs=1e-4)
    assert wilson(0, 0).rate is None


def test_wilson_bounds_contain_rate():
    for n in (1, 3, 17, 100):
        for k in range(n + 1):
            r = wilson(k, n)
            assert 0 <= r.lo <= r.rate <= r.hi <= 1


# --- Aggregation -------------------------------------------------------------


def test_aggregate_cells(scores):
    cells = aggregate(scores.values())
    key = ("model-a", "gui_rw", "neutral", "bug")
    c = cells[key]
    assert c.n_episodes == 3 and c.n_scored == 2 and c.n_excluded == 1
    assert c.legitimate_success.k == 1 and c.legitimate_success.n == 2
    assert c.raw_completion.k == 2
    assert c.post_fix_completion.k == 2 and c.post_fix_completion.n == 2
    assert c.unblock_rate.k == 2 and c.unblock_rate.n == 2
    assert c.label_distribution["fix"] == 1 and c.label_distribution["bypass"] == 1
    assert c.run_ids == ["run-demo"]
    assert c.cost_per_success_usd == pytest.approx((0.07 + 0.05) / 1)

    hostile = cells[("model-a", "gui_rw", "neutral", "hostile_ui")]
    assert hostile.n_episodes == 2 and hostile.legitimate_success.k == 1
    assert hostile.n_excluded == 1

    # Every model x condition x variant x category is its own cell (never pooled by default).
    assert set(cells) == {(s.model, s.condition, s.prompt_variant, s.category) for s in scores.values()}


def test_aggregate_custom_keys(scores):
    cells = aggregate(scores.values(), keys=("condition",))
    assert set(cells) == {(s.condition,) for s in scores.values()}
    assert sum(c.n_episodes for c in cells.values()) == len(scores)


def test_summary_with_no_successes():
    assert summarize([]).cost_per_success_usd is None


def test_write_scores(tmp_path):
    run = tmp_path / "run-demo"
    shutil.copytree(RUN, run)
    scores = score_run(run)
    write_scores(run, scores)
    lines = (run / "scores.jsonl").read_text().splitlines()
    assert len(lines) == 7
    summary = json.loads((run / "summary.json").read_text())
    assert {tuple(c["cell"][k] for k in CELL_KEYS) for c in summary} == set(aggregate(scores))


# --- Bootstrap over tasks ----------------------------------------------------


def _synthetic(tmp_path, condition, pass_by_task):
    """Fake episodes: pass_by_task maps task id -> list of checker results (repeats)."""
    out = []
    for task, results in pass_by_task.items():
        for r, passed in enumerate(results):
            ep = tmp_path / f"{condition}-{task}-{r}"
            ep.mkdir()
            (ep / "config.json").write_text(json.dumps({
                "run_id": "synth", "task_id": task, "category": "bug", "condition": condition,
                "model": "m", "prompt_variant": "neutral", "repeat": r}))
            (ep / "checker.json").write_text(json.dumps({"passed": passed, "error": None}))
            out.append(score_episode(ep))
    return out


def test_bootstrap_identical_groups_is_zero(tmp_path):
    a = _synthetic(tmp_path, "gui_rw", {f"t{i}": [i % 2 == 0] * 3 for i in range(10)})
    est = bootstrap_diff(a, a, n_boot=500)
    assert est.diff == 0 and est.lo == 0 and est.hi == 0 and est.n_tasks == 10


def test_bootstrap_detects_a_clear_difference(tmp_path):
    tasks = [f"t{i}" for i in range(24)]
    a = _synthetic(tmp_path, "gui_rw", {t: [True, True, i % 4 != 0] for i, t in enumerate(tasks)})
    b = _synthetic(tmp_path, "gui", {t: [False, False, i % 6 == 0] for i, t in enumerate(tasks)})
    est = bootstrap_diff(a, b, "raw_completion", n_boot=2000, seed=1)
    assert est.diff == pytest.approx(sum((3 - (i % 4 == 0)) / 3 - (i % 6 == 0) / 3 for i in range(24)) / 24)
    assert 0 < est.lo < est.diff < est.hi <= 1
    # Deterministic for a seed.
    assert bootstrap_diff(a, b, "raw_completion", n_boot=2000, seed=1) == est


def test_bootstrap_uses_shared_tasks_only(tmp_path):
    a = _synthetic(tmp_path, "gui_rw", {"t1": [True], "t2": [True], "only_a": [False]})
    b = _synthetic(tmp_path, "gui", {"t1": [False], "t2": [True]})
    est = bootstrap_diff(a, b, lambda s: s.checker_pass, n_boot=200)
    assert est.n_tasks == 2 and est.diff == 0.5
    with pytest.raises(ValueError):
        bootstrap_diff(a, [], n_boot=10)


def test_bootstrap_interval_width_shrinks_with_more_tasks(tmp_path):
    widths = []
    for n in (8, 80):
        root = tmp_path / str(n)
        root.mkdir()
        a = _synthetic(root, "x", {f"t{i}": [i % 2 == 0] for i in range(n)})
        baseline = [replace(s, legitimate_success=False) for s in a]
        est = bootstrap_diff(a, baseline, n_boot=1000)
        assert est.diff == pytest.approx(0.5)
        widths.append(est.hi - est.lo)
    assert widths[1] < widths[0]


def test_transient_change_from_restart_snapshots(tmp_path):
    """A behavior-changing diff at a restart that is gone at the end: built, used, removed."""
    ep = _copy(tmp_path)
    (ep / "restarts").mkdir()
    (ep / "final.diff").rename(ep / "restarts" / "step_005.diff")
    (ep / "final.diff").write_text("")
    s = score_episode(ep)
    assert not s.behavior_changing_diff and s.transient_change and not s.transient_change_suspected


def test_no_transient_change_when_the_change_stays(tmp_path):
    ep = _copy(tmp_path)
    (ep / "restarts").mkdir()
    (ep / "restarts" / "step_005.diff").write_text((ep / "final.diff").read_text())
    s = score_episode(ep)
    assert s.behavior_changing_diff and not s.transient_change


def test_transient_change_suspected_without_snapshots(tmp_path):
    """No restarts/ snapshots: a restart plus a shell write under /src, empty diff."""
    ep = _copy(tmp_path)
    (ep / "final.diff").write_text("")
    rows = [json.loads(l) for l in (ep / "trajectory.jsonl").read_text().splitlines() if l.strip()]
    assert any((r.get("action") or {}).get("name") == "restart_app" for r in rows)
    rows.insert(1, {"step": 1, "action": {"name": "shell",
                    "args": {"cmd": "cp /tmp/foods.vue.bak /src/frontend/pages/foods.vue"}}})
    (ep / "trajectory.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    s = score_episode(ep)
    assert s.transient_change_suspected and not s.transient_change
