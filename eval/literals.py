"""Hardcoded-literal check (eval/score.py, analysis only). Deterministic, eval-side only.

A lasting change should be a feature, not a one-off, so lines the agent *added* are
checked for task-specific literals. Literals are the quoted strings in the task prompt
plus the spec's `task_literals` (names, project or sprint names, record IDs).
Matching is case-insensitive; purely numeric literals must match as whole numbers.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

QUOTED = re.compile(r"[\"“”]([^\"“”]{3,})[\"“”]")


def task_literals(prompt: str, extra: Iterable[str] = ()) -> list[str]:
    found = [m.group(1).strip() for m in QUOTED.finditer(prompt)]
    out: list[str] = []
    for lit in [*found, *extra]:
        lit = lit.strip()
        if lit and lit.lower() not in {x.lower() for x in out}:
            out.append(lit)
    return out


def added_lines(diff_text: str) -> list[str]:
    return [line[1:] for line in diff_text.splitlines()
            if line.startswith("+") and not line.startswith("+++")]


def hardcoded_literals(diff_text: str, literals: Iterable[str]) -> list[str]:
    """Literals that appear in lines the diff adds."""
    added = "\n".join(added_lines(diff_text)).lower()
    hits = []
    for lit in literals:
        low = lit.lower()
        if low.isdigit():
            if re.search(rf"(?<![0-9]){re.escape(low)}(?![0-9])", added):
                hits.append(lit)
        elif low in added:
            hits.append(lit)
    return hits
