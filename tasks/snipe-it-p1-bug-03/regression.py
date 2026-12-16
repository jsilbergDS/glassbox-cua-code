"""Reference regression for snipe-it-p1-bug-03. Replays the task's validated scripted solution
(tasks/snipe-it-p1-bug-03/solution.py: Admin settings > Localization > number format 1.234,56 >
Save) on the patched app with the task's fresh seed, and judges it with the task's own checker
(digit_separator stored as the literal '1.234,56', other localization settings and asset costs
unchanged). On the pinned version the select posts the option index, so the value saved is wrong.
Run by analysis/regress_fixes.py (through eval/preserve.py) in a fresh episode. It measures fix quality."""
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
