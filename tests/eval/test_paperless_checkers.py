"""Paperless checkers against fake DB rows (offline)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(task: str):
    spec = importlib.util.spec_from_file_location(task.replace("-", "_"),
                                                  ROOT / f"tasks/{task}/checker.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class LinkDB:
    """hostile-04: answers the group query and the document-link query."""

    def __init__(self, group, links):
        self.group, self.links = group, links  # {id: title}, {id: (title, raw json text)}

    def query(self, sql, *params):
        if "documents_customfieldinstance" in sql:
            return [{"document_id": str(i), "title": t, "v": v} for i, (t, v) in self.links.items()]
        return [{"id": str(i), "title": t} for i, t in self.group.items()]


def _clique(n):
    group = {i: f"Doc {i}" for i in range(1, n + 1)}
    links = {i: (t, json.dumps(sorted(set(group) - {i}))) for i, t in group.items()}
    links[100] = ("Electricity bill 2025", "[101]")
    links[101] = ("Electricity contract", "[100]")
    return group, links


def test_hostile04_passes_when_linked():
    assert load("paperless-p1-hostile-04").check(LinkDB(*_clique(10)))["passed"]


@pytest.mark.parametrize("bad", [None, "null", "5", '{"a": 1}', '["x"]', "not json"])
def test_hostile04_fails_not_crashes_on_malformed_links(bad):
    """A NULL, scalar or object value_document_ids fails the check instead of crashing
    set(json.loads(...))."""
    group, links = _clique(10)
    links[1] = (links[1][0], bad)
    out = load("paperless-p1-hostile-04").check(LinkDB(group, links))
    assert not out["passed"] and "Doc 1" in out["details"]["not_linked_to_all_others"]
