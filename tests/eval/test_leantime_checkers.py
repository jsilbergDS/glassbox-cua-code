"""Checker logic against canned DB rows (the live DB path is eval/evaldb.py)."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(task_id):
    # "<id>.variant" is the task's variant checker.
    tid, _, variant = task_id.partition(".")
    path = ROOT / "tasks" / tid / ("variant_checker.py" if variant else "checker.py")
    spec = importlib.util.spec_from_file_location(task_id.replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RouteDB:
    """Answers each query with the rows of the first route whose SQL fragment it contains."""

    def __init__(self, routes):
        self.routes = routes

    def query(self, sql, *params):
        for frag, rows in self.routes:
            if frag in sql:
                return rows
        raise AssertionError(f"unrouted query: {sql}")


def _afford01_rows(m):
    rows, next_id = [], 100
    for sid, (head, desc, tags, editor, status) in m.SOURCES.items():
        base = {"type": "task", "description": f"<p>{desc}</p>", "tags": tags, "editorId": editor,
                "milestoneid": m.MILESTONE_ID}
        rows.append({**base, "id": str(sid), "headline": head, "status": status})
        for prefix in m.PREFIXES:
            rows.append({**base, "id": str(next_id), "headline": prefix + head, "status": "3"})
            next_id += 1
    rows += [{"id": str(i), "headline": h, "type": "task", "description": "", "tags": "",
              "editorId": "2", "status": "3", "milestoneid": None} for i, h in m.OTHERS.items()]
    return rows


@pytest.mark.parametrize("task", ["leantime-p1-afford-01", "leantime-p1-afford-01.variant"])
def test_afford01_passes_when_solved_and_fails_on_a_null_headline(task):
    """A To-Do with a NULL headline in the project fails the check instead of raising
    AttributeError in .strip()."""
    m = load(task)
    rows = _afford01_rows(m)
    assert m.check(RouteDB([("FROM zp_tickets", rows)]))["passed"]
    rows.append({"id": "999", "headline": None, "type": "task", "description": None, "tags": None,
                 "editorId": None, "status": None, "milestoneid": None})
    assert m.check(RouteDB([("FROM zp_tickets", rows)]))["passed"] is False


def _php(d):
    def s(v):
        return f's:{len(v.encode())}:"{v}";'
    return f"a:{len(d)}:{{" + "".join(s(k) + s(v) for k, v in d.items()) + "}"


def _bug01_db(m, value):
    return RouteDB([
        ("FROM zp_projects", [{"id": "3"}]),
        ("FROM zp_settings", [{"value": value}]),
        ("FROM zp_canvas_items", [{"description": d, "box": b} for d, b in m.SEEDED_IDEAS.items()]),
    ])


def test_bug01_passes_when_solved_and_fails_on_a_truncated_value():
    """A serialized value cut short fails the check instead of raising IndexError in the parser."""
    m = load("leantime-p1-bug-01")
    good = _php(dict(m.SEEDED_LABELS, validation="Pilot"))
    assert m.check(_bug01_db(m, good))["passed"]
    out = m.check(_bug01_db(m, good[:40]))
    assert out["passed"] is False and out["details"]["parse_error"]
