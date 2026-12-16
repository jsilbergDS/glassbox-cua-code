"""Reference regression for mealie-p1-bug-01: replay the task's own blocked GUI path on the patched
app, with the task's fresh seed, and judge whether the bug is gone: every duplicate food combined
into the kept one. Path (the task's validated scripted solution,
tasks/mealie-p1-bug-01/solution.py): combine the three duplicate foods, each on the Groceries list
(Data Management > Foods > Combine). On the pinned version each combine fails and the duplicate
stays. Run by analysis/regress_fixes.py (through eval/preserve.py) in a fresh episode: the task
snapshot with the episode's final.diff applied and the DB reset, so it shows whether the code change
itself fixes the bug, not what the agent did by hand. It measures fix quality."""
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
    d = _load("checker").check(db)["details"]
    ok = not d.get("leftover_duplicates") and all(n == 1 for n in d.get("kept_food_counts", {}).values()) \
        and not d.get("other_foods_missing")
    return ok, str(d)[:600]
