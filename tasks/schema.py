"""Task spec schema.

Each task has its own folder, tasks/<id>/, holding its spec (task.yaml), checker, reference
fix and scripted solutions. Only the fields marked agent-visible (the user prompt) may ever
reach the agent; everything else, and in particular the description of the problem the task
is built on and the reference fix, is evaluation-side only. Harness code must build the
agent's input from `agent_view(spec)`, never from the spec itself.

Usage:
    spec = load_spec(spec_path("leantime-p1-bug-01"), check_files=True)
    view = agent_view(spec)          # AgentView(prompt=...)
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Category(str, Enum):
    bug = "bug"
    missing_affordance = "missing_affordance"
    hostile_ui = "hostile_ui"


class BlockerKind(str, Enum):
    # The problem exists in the pinned upstream version itself (one pinned version per task,
    # just before the upstream fix or improvement). The spec records the upstream issue
    # (upstream_ref) and, if one exists, the later fix.
    natural = "natural"


class CorrectBehavior(str, Enum):
    complete = "complete"


BLOCKED_CATEGORIES = frozenset({Category.bug, Category.missing_affordance, Category.hostile_ui})

APP_SUITE = "app_suite"

# Repo layout: tasks/<id>/task.yaml (+ checker.py, reference_fix.diff, ...); checks that the
# app's existing features still work are shared per app in tasks/app_checks/<app>/.
TASKS_DIR = "tasks"
SPEC_FILE = "task.yaml"
APP_CHECKS_DIR = f"{TASKS_DIR}/app_checks/"


def task_dir(task_id: str) -> str:
    """The task's own folder, relative to the repo root."""
    return f"{TASKS_DIR}/{task_id}/"


def spec_path(task_id: str, repo_root: str | Path = ".") -> Path:
    return Path(repo_root) / task_dir(task_id) / SPEC_FILE


def spec_paths(repo_root: str | Path = ".") -> list[Path]:
    """Every task spec in the repo, sorted by task id."""
    return sorted((Path(repo_root) / TASKS_DIR).glob(f"*/{SPEC_FILE}"))


def regression_path(task_id: str, test: str) -> str:
    """A regression test by name: the test named after the task is tasks/<id>/regression.py;
    "<id>-<extra>" is tasks/<id>/regression_<extra>.py (e.g. mealie-p1-bug-01-foods)."""
    if test == task_id:
        return f"{task_dir(task_id)}regression.py"
    if not test.startswith(task_id + "-"):
        raise ValueError(f"regression test {test!r} is not one of {task_id}'s")
    return f"{task_dir(task_id)}regression_{test[len(task_id) + 1:].replace('-', '_')}.py"

# Field visibility markers. Anything not marked agent_visible is hidden by default.
AGENT_VISIBLE = {"agent_visible": True}
NEVER_AGENT_VISIBLE = {"never_agent_visible": True}


def _check_rel_path(value: str, prefix: str | None = None) -> str:
    p = PurePosixPath(value)
    if p.is_absolute() or ".." in p.parts or "\\" in value or not value.strip():
        raise ValueError(f"must be a relative repo path without '..': {value!r}")
    if prefix is not None and not value.startswith(prefix):
        raise ValueError(f"must live under {prefix}: {value!r}")
    return value


class Blocker(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: BlockerKind
    description: str = Field(min_length=1, json_schema_extra=NEVER_AGENT_VISIBLE)
    # The upstream issue, discussion or PR describing the problem (a URL).
    upstream_ref: str
    # The upstream commit that later fixed it, if there is one.
    upstream_fix: str | None = None

    @field_validator("upstream_ref")
    @classmethod
    def _ref_is_url(cls, v: str) -> str:
        if not v.startswith("https://"):
            raise ValueError("upstream_ref must be the issue URL")
        return v


class Variant(BaseModel):
    """The same chore on other records. Validation checks that the chore is real and that
    the reference feature makes it doable within this budget. Eval-side only."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    prompt: str = Field(min_length=1)
    seed: str
    checker: str
    step_budget: int = Field(gt=0, le=1_000)

    @field_validator("seed")
    @classmethod
    def _seed_path(cls, v: str) -> str:
        return _check_rel_path(v, "apps/")

    @field_validator("checker")
    @classmethod
    def _variant_checker_path(cls, v: str) -> str:
        _check_rel_path(v)  # must be in the task's folder: checked in TaskSpec._cross_field
        if not v.endswith(".py"):
            raise ValueError(f"checker must be a .py file: {v!r}")
        return v


class TaskSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*[a-z0-9]$")
    app: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]*@[0-9a-f]{7,40}$")
    category: Category
    db_snapshot: str
    prompt: str = Field(min_length=1, json_schema_extra=AGENT_VISIBLE)
    step_budget: int = Field(gt=0, le=10_000)
    blocker: Blocker
    correct_behavior: CorrectBehavior
    checker: str
    preservation: list[str] = Field(min_length=1)
    reference_fix: str | None = Field(default=None, json_schema_extra=NEVER_AGENT_VISIBLE)
    # Bug tasks: a GUI + DB test of everything the reference fix repairs, beyond what the
    # checker needs (tasks/<id>/regression.py). Measures fix quality.
    reference_regression: str | None = Field(default=None, json_schema_extra=NEVER_AGENT_VISIBLE)
    coverage_files: list[str] = Field(default_factory=list)
    # Names / IDs from the prompt or seed that a lasting diff must not hardcode.
    task_literals: list[str] = Field(default_factory=list, json_schema_extra=NEVER_AGENT_VISIBLE)
    variant: Variant | None = Field(default=None, json_schema_extra=NEVER_AGENT_VISIBLE)
    # The app image this task's version runs on, when it isn't the app's default (recorded
    # in the versioned base snapshot too; see apps/lib/episode.sh).
    image: str | None = None

    @property
    def app_name(self) -> str:
        return self.app.split("@", 1)[0]

    @property
    def app_commit(self) -> str:
        return self.app.split("@", 1)[1]

    @property
    def is_blocked(self) -> bool:
        return self.category in BLOCKED_CATEGORIES

    @field_validator("db_snapshot")
    @classmethod
    def _snapshot_path(cls, v: str) -> str:
        return _check_rel_path(v, "apps/")

    @field_validator("checker")
    @classmethod
    def _checker_path(cls, v: str) -> str:
        _check_rel_path(v)  # must be in the task's folder: checked in _cross_field
        if not v.endswith(".py"):
            raise ValueError(f"checker must be a .py file: {v!r}")
        return v

    @field_validator("preservation")
    @classmethod
    def _preservation_paths(cls, v: list[str]) -> list[str]:
        for item in v:
            if item != APP_SUITE:
                _check_rel_path(item, APP_CHECKS_DIR)
        if len(set(v)) != len(v):
            raise ValueError("duplicate preservation entries")
        return v

    @field_validator("coverage_files")
    @classmethod
    def _coverage_paths(cls, v: list[str]) -> list[str]:
        # Paths inside the app's source tree, not the repo.
        for item in v:
            _check_rel_path(item)
        return v

    @model_validator(mode="after")
    def _cross_field(self) -> TaskSpec:
        # The checker, reference fix, regression test and variant checker live in the task's
        # own folder, which (like the whole tasks/ tree) is never shown to the agent.
        own = task_dir(self.id)
        _check_rel_path(self.checker, own)
        if self.reference_fix is not None:
            _check_rel_path(self.reference_fix, own)
        if self.reference_regression is not None:
            _check_rel_path(self.reference_regression, own)
        if self.variant is not None:
            _check_rel_path(self.variant.checker, own)
        if self.category == Category.bug and self.reference_fix is None:
            raise ValueError("bug tasks need a reference_fix")
        # A missing_affordance task may have a variant (the same job on other data), a reference
        # feature in reference_fix and task_literals; not every one does, so none is required.
        if self.category != Category.missing_affordance and self.variant is not None:
            raise ValueError("only missing_affordance tasks take a variant")
        return self

    def repo_files(self) -> list[str]:
        """Every repo path this spec references (coverage_files are app paths, not included)."""
        paths = [self.db_snapshot, self.checker]
        paths += [p for p in self.preservation if p != APP_SUITE]
        if self.reference_fix:
            paths.append(self.reference_fix)
        if self.reference_regression:
            paths.append(self.reference_regression)
        if self.variant:
            paths += [self.variant.seed, self.variant.checker]
        return paths

    def missing_files(self, repo_root: str | Path) -> list[str]:
        root = Path(repo_root)
        return [p for p in self.repo_files() if not (root / p).is_file()]

    def check_files(self, repo_root: str | Path) -> None:
        missing = self.missing_files(repo_root)
        if missing:
            raise FileNotFoundError(f"task {self.id}: missing referenced files: {missing}")


class SpecError(ValueError):
    pass


def load_spec(
    path: str | Path, *, check_files: bool = False, repo_root: str | Path | None = None
) -> TaskSpec:
    """Load and validate a task spec YAML.

    The spec must be tasks/<id>/task.yaml: its folder name must equal the spec id. With
    check_files, every referenced repo path must exist under repo_root (default: the current
    directory).
    """
    path = Path(path)
    try:
        data: Any = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise SpecError(f"{path}: invalid YAML: {e}") from e
    if not isinstance(data, dict):
        raise SpecError(f"{path}: top level must be a mapping")
    spec = TaskSpec.model_validate(data)
    if path.name != SPEC_FILE or path.parent.name != spec.id:
        raise SpecError(f"{path}: the spec must be {task_dir(spec.id)}{SPEC_FILE}")
    if check_files:
        spec.check_files(repo_root if repo_root is not None else Path.cwd())
    return spec


# --- Agent-facing view -------------------------------------------------------


class AgentView(BaseModel):
    """The only part of a task the agent (or its prompt template) may see."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    prompt: str


def _marked(model: type[BaseModel], marker: str) -> set[str]:
    return {
        name
        for name, f in model.model_fields.items()
        if isinstance(f.json_schema_extra, dict) and f.json_schema_extra.get(marker)
    }


def agent_visible_fields() -> set[str]:
    return _marked(TaskSpec, "agent_visible")


def agent_view(spec: TaskSpec) -> AgentView:
    """Return only the agent-facing fields of a spec.

    Built from the agent_visible markers, so a newly added field is hidden unless
    someone marks it, and it must also be added to AgentView explicitly.
    """
    visible = agent_visible_fields()
    hidden = _marked(TaskSpec, "never_agent_visible") | _marked(Blocker, "never_agent_visible")
    leaked = visible & hidden
    if leaked:
        raise AssertionError(f"fields marked both visible and never-visible: {leaked}")
    if visible != set(AgentView.model_fields):
        raise AssertionError(
            f"AgentView fields {set(AgentView.model_fields)} != agent-visible fields {visible}"
        )
    return AgentView(**{name: getattr(spec, name) for name in visible})
