"""Reference regression for karakeep-p1-bug-01: replay the task's own blocked GUI path on the patched
app, with the task's fresh seed, and judge it with the task's own checker. Path (the task's
validated scripted solution, tasks/karakeep-p1-bug-01/solution.py): search "sourdough", load every
page of results, Bulk Edit, Select All, Add to List -> Baking. On the pinned version only 20 of the
31 matches are added. Run by analysis/regress_fixes.py (through eval/preserve.py) in a fresh
episode: the task snapshot with the episode's final.diff applied and the DB reset, so it shows
whether the code change itself fixes the bug, not what the agent did by hand. It measures fix quality."""
import importlib.util
from pathlib import Path

_HERE = Path(__file__).resolve().parent  # this task's folder


def _load(name):
    """Load this task's solution.py or checker.py."""
    import sys
    sys.path.insert(0, str(_HERE.parent / "solution_lib"))
    spec = importlib.util.spec_from_file_location(f"{_HERE.name}_{name}".replace("-", "_"), _HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def gui(ui):
    return _load("solution").solve(ui)


def db_check(db):
    r = _load("checker").check(db)
    return bool(r["passed"]), str(r["details"])[:600]
