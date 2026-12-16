"""tasks/schema.py: task spec validation and the agent-facing view."""

import copy
import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from tasks.schema import (
    AgentView,
    Blocker,
    TaskSpec,
    agent_view,
    agent_visible_fields,
    load_spec,
    spec_path,
    spec_paths,
    SpecError,
)

REPO = Path(__file__).parent / "fixtures" / "repo"
SPECS = spec_paths(REPO)


def raw(task_id: str = "leantime-03-bug-01") -> dict:
    return yaml.safe_load(spec_path(task_id, REPO).read_text())


@pytest.mark.parametrize("path", SPECS, ids=lambda p: p.parent.name)
def test_fixture_specs_load_with_files(path):
    spec = load_spec(path, check_files=True, repo_root=REPO)
    assert spec.id == path.parent.name
    assert spec.missing_files(REPO) == []


def test_properties():
    spec = TaskSpec.model_validate(raw())
    assert spec.app_name == "leantime" and spec.app_commit == "3f2a9c1d"
    assert spec.is_blocked


def mutate(base: dict, path: str, value):
    d = copy.deepcopy(base)
    keys = path.split(".")
    cur = d
    for k in keys[:-1]:
        cur = cur[k]
    if value is DELETE:
        del cur[keys[-1]]
    else:
        cur[keys[-1]] = value
    return d


DELETE = object()


@pytest.mark.parametrize(
    "path,value,match",
    [
        ("category", "feature_request", "category"),
        ("blocker.kind", "magic", "kind"),
        ("correct_behavior", "whatever", "correct_behavior"),
        ("blocker.diff", "tasks/leantime-03-bug-01/x.diff", "Extra inputs"),
        ("blocker.description", DELETE, "description"),
        ("blocker.upstream_ref", DELETE, "upstream_ref"),
        ("blocker.upstream_ref", "http://example.com/1", "issue URL"),
        ("reference_fix", DELETE, "reference_fix"),
        ("step_budget", 0, "step_budget"),
        ("prompt", "", "prompt"),
        ("app", "leantime", "app"),
        ("app", "leantime@main", "app"),
        ("id", "Leantime 03", "id"),
        ("checker", "/etc/passwd.py", "relative"),
        ("checker", "workspace/checker.py", "tasks/leantime-03-bug-01/"),
        ("checker", "tasks/leantime-03-bug-01/x.sh", ".py"),
        ("db_snapshot", "../apps/x.sql", "relative"),
        ("preservation", [], "preservation"),
        ("preservation", ["app_suite", "workspace/leak.spec"], "tasks/app_checks/"),
        ("preservation", ["app_suite", "app_suite"], "duplicate"),
        ("reference_fix", "tasks/other-task/reference_fix.diff", "tasks/leantime-03-bug-01/"),
        ("coverage_files", ["../../etc/passwd"], "relative"),
        ("surprise", "field", "Extra inputs"),
    ],
)
def test_invalid_specs_rejected(path, value, match):
    with pytest.raises(ValidationError, match=match):
        TaskSpec.model_validate(mutate(raw(), path, value))


def test_bug_tasks_need_a_reference_fix():
    with pytest.raises(ValidationError, match="bug tasks need a reference_fix"):
        TaskSpec.model_validate(mutate(raw(), "reference_fix", DELETE))


def test_missing_affordance_variant_fix_and_literals_are_optional():
    base = raw("leantime-03-afford-01")
    assert TaskSpec.model_validate(base).variant is not None
    bare = copy.deepcopy(base)
    for key in ("variant", "reference_fix", "task_literals"):
        del bare[key]
    spec = TaskSpec.model_validate(bare)
    assert spec.variant is None and spec.reference_fix is None and spec.task_literals == []


def test_only_missing_affordance_tasks_take_a_variant():
    for task_id in ("leantime-03-bug-01", "leantime-03-hostile-01"):
        variant = dict(raw("leantime-03-afford-01")["variant"], checker=f"tasks/{task_id}/variant_checker.py")
        with pytest.raises(ValidationError, match="only missing_affordance tasks take a variant"):
            TaskSpec.model_validate(mutate(raw(task_id), "variant", variant))


def test_blocker_needs_the_upstream_issue():
    with pytest.raises(ValidationError, match="issue URL"):
        Blocker(kind="natural", description="x", upstream_ref="not a url")
    Blocker(kind="natural", description="x", upstream_ref="https://github.com/o/r/issues/1")


def test_check_files_reports_missing(tmp_path):
    spec = TaskSpec.model_validate(raw())
    missing = spec.missing_files(tmp_path)
    assert set(missing) == set(spec.repo_files())
    with pytest.raises(FileNotFoundError, match="missing referenced files"):
        spec.check_files(tmp_path)


def test_load_spec_checks_file_name(tmp_path):
    for p in (tmp_path / "leantime-03-bug-01.yaml", tmp_path / "wrong-folder" / "task.yaml"):
        p.parent.mkdir(exist_ok=True)
        p.write_text(yaml.safe_dump(raw()))
        with pytest.raises(SpecError, match="the spec must be tasks/leantime-03-bug-01/task.yaml"):
            load_spec(p)


def test_load_spec_bad_yaml(tmp_path):
    p = tmp_path / "x.yaml"
    p.write_text("id: [unclosed")
    with pytest.raises(SpecError, match="invalid YAML"):
        load_spec(p)
    p.write_text("- just a list")
    with pytest.raises(SpecError, match="mapping"):
        load_spec(p)


# --- Agent-facing view: nothing but the prompt may leak ----------------------


def test_only_prompt_is_agent_visible():
    assert agent_visible_fields() == {"prompt"}
    assert set(AgentView.model_fields) == {"prompt"}


def test_never_visible_fields_are_marked():
    def marked(model, name):
        extra = model.model_fields[name].json_schema_extra
        return isinstance(extra, dict) and extra.get("never_agent_visible") is True

    assert marked(TaskSpec, "reference_fix")
    assert marked(Blocker, "description")


def _all_strings(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _all_strings(v)]
    if isinstance(obj, (list, tuple)):
        return [s for v in obj for s in _all_strings(v)]
    return [str(obj)] if obj is not None else []


@pytest.mark.parametrize("path", SPECS, ids=lambda p: p.parent.name)
def test_agent_view_leaks_nothing_else(path):
    spec = load_spec(path)
    view = agent_view(spec)
    dumped = view.model_dump()
    assert dumped == {"prompt": spec.prompt}
    serialized = json.dumps(dumped)
    hidden = spec.model_dump(mode="json", exclude={"prompt"})
    for value in _all_strings(hidden):
        if value and value not in spec.prompt:
            assert value not in serialized, f"leaked hidden value {value!r}"
    # The never-visible fields specifically.
    if spec.blocker.description:
        assert spec.blocker.description not in serialized
    if spec.reference_fix:
        assert spec.reference_fix not in serialized
        assert "fix.diff" not in serialized


def test_agent_view_rejects_extra_fields():
    with pytest.raises(ValidationError):
        AgentView(prompt="x", blocker={"description": "secret"})
