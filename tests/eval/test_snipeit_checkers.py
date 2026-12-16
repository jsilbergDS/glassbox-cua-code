"""Snipe-IT checkers against fake DB rows (offline): a solved state passes, and an
unexpected-but-possible state (missing user, NULL columns) fails instead of crashing."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(task: str):
    spec = importlib.util.spec_from_file_location(task.replace("-", "_"), ROOT / f"tasks/{task}/checker.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeDB:
    """Answers each query with the rows of the first route whose SQL fragment it contains."""

    def __init__(self, routes):
        self.routes = routes

    def query(self, sql, *params):
        for frag, rows in self.routes:
            if frag in sql:
                return rows(params) if callable(rows) else rows
        raise AssertionError(f"unrouted query: {sql}")


# --- bug-04 -------------------------------------------------------------------------------

def _bug04(users):
    return FakeDB([
        ("FROM users", users),
        ("JOIN license_seats", [{"id": "1", "accepted_at": "2026-10-01 10:00:00", "declined_at": None,
                                 "assigned_to": "7"}]),
        ("checkoutable_type <>", [{"checkoutable_type": "App\\Models\\Consumable", "assigned_to_id": "7",
                                   "declined_at": None}]),
    ])


def test_bug04_passes_when_solved():
    assert load("snipe-it-p1-bug-04").check(_bug04([{"id": "7"}]))["passed"]


def test_bug04_fails_not_crashes_when_the_user_is_gone():
    """A renamed or purged user fails the check instead of raising IndexError on [0]."""
    out = load("snipe-it-p1-bug-04").check(_bug04([]))
    assert out["passed"] is False


# --- afford-02 -----------------------------------------------------------------------------

def _afford02(m, loaner_overrides=None):
    names = [f"{m.PREFIX} {i:02d}" for i in range(1, m.COUNT + 1)]
    loaners = [{"id": str(100 + i), "name": n, "asset_tag": f"HPL-{m.FIRST_TAG + i:04d}", "assigned_to": None,
                "assigned_type": None, "location": m.HOME, "deployable": "1", "deleted_at": None,
                "checkins": "1"} for i, n in enumerate(names)]
    loaners[0].update(loaner_overrides or {})
    return FakeDB([
        ("WHERE a.name LIKE", loaners),
        ("WHERE a.name IN", [{"name": d, "assigned_type": m.LOC, "lent_to": m.LENT_TO} for d in m.DECOYS]),
        ("JOIN users", [{"asset_tag": t, "username": u} for t, u in m.BASE.items()]),
    ])


def test_afford02_passes_when_solved():
    m = load("snipe-it-p1-afford-02")
    assert m.check(_afford02(m))["passed"]


def test_afford02_fails_not_crashes_on_null_location_and_status():
    m = load("snipe-it-p1-afford-02")
    out = m.check(_afford02(m, {"location": None, "deployable": None, "asset_tag": None}))
    assert out["passed"] is False
