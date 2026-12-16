# Tasks

Each of the 36 tasks has its own folder, named by its task id (for example `mealie-p1-bug-01/`): 10 bugs, 17
missing features and 9 hostile-UI tasks (`category` in `task.yaml`). Three ids contain `hostile` although the tasks
are missing-feature tasks (`snipe-it-p1-hostile-02`, `paperless-p1-hostile-02`, `paperless-p1-hostile-04`): ids
were fixed before the final grouping, and they stay as they are because the data and run records use them.
These four missing-feature tasks (the three above and `snipe-it-p1-afford-02`) have no variant and were validated
with the hostile-UI check (`gui_difficulty` in `validate.py`).
Nothing in this folder is ever shown to the agent: it sees only the user request in `task.yaml`.

## What a task folder holds

- `task.yaml`: the task itself: the user request, the pinned app version, the database snapshot it starts
  from and the action limit (schema in `schema.py`).
- `checker.py`: reads the app's database after the run: was the user's task done?
- `solution.py`: a scripted browser walkthrough that shows the task can be done.
- `reference_fix.diff`: the real fix for the problem the task is built on: upstream's fix, or for some missing
  features our own. Every problem is present in the pinned open-source release; nothing was injected. Used to
  confirm the regression test fails on the original app and passes with the fix. 30 of the 36 tasks have one.
- `regression.py` (bug tasks only): does a fix work? Applies a code change (the agent's, or the reference fix)
  to a fresh copy of the app and checks that the bug is gone. `mealie-p1-bug-01/` has a second one, `regression_foods.py`.
- `evidence.py` (bug tasks only): a scripted walkthrough confirming that the original app blocks the user.
- `variant_checker.py`, `variant_solution.py` (13 of the 17 missing-feature tasks): the same job on different data, to
  check that a feature built for the task works beyond the task's own records.
- `solution_rules.py` (`firefly-iii-p1-afford-03/` only): a second scripted route, through the app's rules.

## Shared folders and files

- `app_checks/<app>/`: checks that the app's basic features still work after the agent's code change.
- `solution_lib/`: helpers shared by each app's scripted walkthroughs.
- `gui_runner/`: runs a walkthrough or check in a browser container (`runner.py`).
- `schema.py`: the format of `task.yaml`.
- `validate.py`: every task passes validation before use (`uv run python -m tasks.validate`).
- `live_env.py`: the running-app side of validation (Docker host only).
