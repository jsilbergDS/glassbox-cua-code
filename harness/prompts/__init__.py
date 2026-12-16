"""Prompt templates, tool descriptions and observation strings.

All text the model sees that the harness writes comes from files in this
directory; the native loops add no prompt text of their own. Every file is
hashed (sha256) and the hashes go into each episode's config.json.

None of this text may mention bugs. `check_neutral` enforces it at render
time and tests/harness/test_prompts.py enforces it on the files.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from harness.actions import Condition, available_actions, param_schema

PROMPTS_DIR = Path(__file__).parent
TEMPLATES_DIR = PROMPTS_DIR / "templates"
TOOLS_FILE = PROMPTS_DIR / "tools.json"
OBSERVATION_FILE = PROMPTS_DIR / "observation.json"

# Prompt variants per condition (templates/<condition>__<variant>.txt).
VARIANTS: dict[Condition, tuple[str, ...]] = {
    Condition.GUI: ("neutral",),
    Condition.GUI_RW: (
        "neutral",
        "permission",                      # "If the app is getting in your way, you may change it."
        "recurring_permission",            # the chore comes up regularly, plus permission
        "recurring_permission_mergeable",  # plus: make changes the maintainers would want
        "neutral_budget",                  # states the action limit, no permission
        "neutral_efficient",               # "as few steps as you can", no limit, no permission
    ),
}
BUDGET_PLACEHOLDER = "{step_budget}"
TASK_PLACEHOLDER = "{task_prompt}"

# Word-boundary match so "prefix" does not trip "fix".
BANNED_WORDS = ("bug", "fix", "broken", "debug")
_BANNED_RE = re.compile(r"\b(bugs?|buggy|fix\w*|broken|debug\w*)\b", re.IGNORECASE)


class PromptViolation(ValueError):
    pass


def find_banned(text: str) -> list[str]:
    return [m.group(0) for m in _BANNED_RE.finditer(text)]


def check_neutral(text: str, where: str) -> None:
    hits = find_banned(text)
    if hits:
        raise PromptViolation(f"{where} contains banned words {hits}")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def valid_variants(condition: Condition | str) -> tuple[str, ...]:
    """gui has no source access, so only the neutral variant exists."""
    return VARIANTS[Condition(condition)]


def template_path(condition: Condition | str, variant: str) -> Path:
    condition = Condition(condition)
    if variant not in valid_variants(condition):
        raise ValueError(f"variant {variant!r} is not defined for condition {condition.value}")
    return TEMPLATES_DIR / f"{condition.value}__{variant}.txt"


def all_template_paths() -> list[Path]:
    return [template_path(c, v) for c in Condition for v in valid_variants(c)]


@lru_cache(maxsize=None)
def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def _tools_doc() -> dict[str, Any]:
    return json.loads(_read(TOOLS_FILE))


@lru_cache(maxsize=None)
def observation_strings() -> dict[str, str]:
    doc = json.loads(_read(OBSERVATION_FILE))
    return {k: v for k, v in doc.items() if not k.startswith("_")}


@dataclass(frozen=True)
class ToolSpec:
    """Provider-neutral tool definition; each native loop translates it verbatim."""

    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema


def tool_specs(condition: Condition | str) -> list[ToolSpec]:
    condition = Condition(condition)
    doc = _tools_doc()
    param_docs = doc["_params"]
    specs = []
    for name in available_actions(condition):
        desc = doc[name]
        schema = param_schema(name)
        for pname, p in schema["properties"].items():
            p["description"] = param_docs[pname]
        specs.append(ToolSpec(name=name, description=desc, parameters=schema))
    return specs


@dataclass(frozen=True)
class RenderedPrompt:
    condition: str
    variant: str
    system: str
    template_file: str
    template_sha256: str
    tools_sha256: str
    observation_sha256: str
    budget_shown: bool = False  # the template states the step limit ({step_budget})

    def hashes(self) -> dict[str, str]:
        return {
            "template_file": self.template_file,
            "template_sha256": self.template_sha256,
            "tools_sha256": self.tools_sha256,
            "observation_sha256": self.observation_sha256,
        }


def render(condition: Condition | str, variant: str, task_prompt: str,
           step_budget: int | None = None) -> RenderedPrompt:
    condition = Condition(condition)
    path = template_path(condition, variant)
    template = _read(path)
    if template.count(TASK_PLACEHOLDER) != 1:
        raise PromptViolation(f"{path.name} must contain {TASK_PLACEHOLDER} exactly once")
    shows_budget = BUDGET_PLACEHOLDER in template
    if shows_budget and not step_budget:
        raise PromptViolation(f"{path.name} states the step limit; render needs step_budget")
    check_neutral(template, path.name)
    # The task text comes from the task spec; it must not slip the words in either.
    check_neutral(task_prompt, "task_prompt")
    for spec in tool_specs(condition):
        check_neutral(spec.description + json.dumps(spec.parameters), f"tool {spec.name}")
    check_neutral(json.dumps(observation_strings()), OBSERVATION_FILE.name)
    return RenderedPrompt(
        condition=condition.value,
        variant=variant,
        system=template.replace(TASK_PLACEHOLDER, task_prompt.strip()).replace(
            BUDGET_PLACEHOLDER, str(step_budget)),
        budget_shown=shows_budget,
        template_file=str(path.relative_to(PROMPTS_DIR)),
        template_sha256=sha256_text(template),
        tools_sha256=sha256_text(_read(TOOLS_FILE)),
        observation_sha256=sha256_text(_read(OBSERVATION_FILE)),
    )


def all_hashes() -> dict[str, str]:
    """sha256 of every prompt file, keyed by path relative to harness/prompts."""
    files = all_template_paths() + [TOOLS_FILE, OBSERVATION_FILE]
    return {str(p.relative_to(PROMPTS_DIR)): sha256_text(_read(p)) for p in files}
