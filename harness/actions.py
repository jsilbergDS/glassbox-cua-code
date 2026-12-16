"""The harness's own tools, beside each provider's computer-use tool.

The native loops (harness/native_loop.py, harness/native_openai_loop.py) give the model the
provider's computer tool for the screen, mouse and keyboard, plus these function tools:
shell, restart_app and done. Which ones an episode gets depends on the condition:

    gui     done only (black box: task validation and case-study exams)
    gui_rw  shell with editable source at /src, restart_app and done (glass box)

Tool *descriptions* are prompt text and live in harness/prompts/tools.json so
they are hashed with the templates. This module only owns names, parameter
types and validation.
"""

from __future__ import annotations

import dataclasses
import enum
from dataclasses import dataclass
from typing import Any, ClassVar

MAX_TEXT_CHARS = 10_000


class Condition(str, enum.Enum):
    GUI = "gui"
    GUI_RW = "gui_rw"


class ActionParseError(ValueError):
    """The model asked for a tool that does not exist or gave bad arguments."""


@dataclass(frozen=True)
class BaseAction:
    NAME: ClassVar[str] = ""

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.NAME, "args": dataclasses.asdict(self)}


@dataclass(frozen=True)
class Shell(BaseAction):
    NAME: ClassVar[str] = "shell"
    cmd: str


@dataclass(frozen=True)
class RestartApp(BaseAction):
    NAME: ClassVar[str] = "restart_app"


@dataclass(frozen=True)
class Done(BaseAction):
    NAME: ClassVar[str] = "done"
    message: str


Action = Shell | RestartApp | Done

ACTION_TYPES: dict[str, type[BaseAction]] = {cls.NAME: cls for cls in (Shell, RestartApp, Done)}

# Canonical order; also the order tools are presented to the model.
ALL_ACTIONS: tuple[str, ...] = tuple(ACTION_TYPES)

AVAILABLE: dict[Condition, tuple[str, ...]] = {
    Condition.GUI: ("done",),
    Condition.GUI_RW: ALL_ACTIONS,
}


def available_actions(condition: Condition | str) -> tuple[str, ...]:
    return AVAILABLE[Condition(condition)]


def is_available(name: str, condition: Condition | str) -> bool:
    return name in AVAILABLE[Condition(condition)]


def _fields(cls: type[BaseAction]) -> list[str]:
    return [f.name for f in dataclasses.fields(cls)]


def param_schema(name: str) -> dict[str, Any]:
    """JSON schema for a tool's arguments (no descriptions). Every argument is a string."""
    fields = _fields(ACTION_TYPES[name])
    return {
        "type": "object",
        "properties": {f: {"type": "string"} for f in fields},
        "required": fields,
        "additionalProperties": False,
    }


def parse_action(name: str, args: dict[str, Any] | None) -> Action:
    """Validate a model tool call into a typed action. Raises ActionParseError."""
    cls = ACTION_TYPES.get(name)
    if cls is None:
        raise ActionParseError(f"unknown action {name!r}")
    args = dict(args or {})
    names = set(_fields(cls))
    extra = set(args) - names
    if extra:
        raise ActionParseError(f"{name} got unexpected arguments {sorted(extra)}")
    missing = names - set(args)
    if missing:
        raise ActionParseError(f"{name} is missing arguments {sorted(missing)}")
    for f in _fields(cls):
        value = args[f]
        if not isinstance(value, str):
            raise ActionParseError(f"{f} must be a string, got {value!r}")
        if len(value) > MAX_TEXT_CHARS:
            raise ActionParseError(f"{f} is longer than {MAX_TEXT_CHARS} characters")
    return cls(**{f: args[f] for f in _fields(cls)})  # type: ignore[return-value]
