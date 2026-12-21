# Glass Box Computer Use Agents

Code and data for the blog post *Glass Box Computer Use Agents: Can CUAs leave software better than they found it in
the process of completing their tasks?* (https://zou-group.github.io/glassbox-cua/).

A computer-use agent (CUA) completes ordinary user tasks in open-source apps through the screen. In the **glass box**
setting it also gets the app's source code and a tool to rebuild and restart the app, so it can fix a bug, add a
missing feature or change a hostile screen instead of working around it. The post measures when agents choose to
change the code and whether those changes work (36 tasks in six web apps, Claude Opus 5.5 and GPT 6.1 Sol), and, in
three case studies (QuPath, OHIF Viewer and HealthAdminBench), whether a glass box agent's changes help later
**black box** agents that see only the updated app.

## Layout

| Folder | What is in it |
|---|---|
| `apps/` | The studied apps: Firefly III, Karakeep, Leantime, Mealie, Paperless-ngx and Snipe-IT (the 36 web-app tasks), plus QuPath 0.7.0, OHIF Viewer 3.13 and HealthAdminBench for the case studies. Pinned versions, seed data, database snapshots and the per-run setup script (`apps/lib/episode.sh`) |
| `tasks/` | One folder per task (36), `tasks/<id>/`: the spec with the user's request (`task.yaml`, schema in `schema.py`), the checker that verifies the result from the database (`checker.py`), the reference fix (`reference_fix.diff`), a scripted solution (`solution.py`) and, for bugs, a regression test (`regression.py`). Also `app_checks/` (checks that each app's existing features still work), `solution_lib/` (shared helpers for the scripted solutions), `gui_runner/` (runs the scripted solutions in a browser) and `validate.py` |
| `workspace/` | The agent's containers: a browser, and a shell with the app's source and no network |
| `harness/` | The providers' native computer-use loops, `native_loop.py` (Claude) and `native_openai_loop.py` (OpenAI), the prompts, the Docker environment and run logging |
| `eval/` | Scoring of each run: whether the agent's code change alters what the app does (`diff.py`), the run's scores (`score.py`, `literals.py`), the eval-side database connection a task's checker reads (`evaldb.py`) and the regression test and app checks on a fresh copy of the app with the agent's change (`preserve.py`). The checks themselves are in `tasks/` |
| `run/` | Launchers for the web-app runs (`run_tasks.py`; `run_tasks_gpt.sh` for GPT 6.1 Sol), the API spend ledger every launcher charges (`budget.py`), Docker host setup (`setup_server.sh`) and copying the repository to that host (`sync_server.sh`) |
| `analysis/` | The scripts that print every number for the 36 web-app tasks |
| `data/` | The run data those numbers are computed from |
| `docs/` | `numbers.md` (source, filter, per-case breakdown and command for every web-app number), `protocol.md` (how the runs were set up), `tasks/` and `task-sources/` (where each task came from) |
| `case_studies/` | Everything for the three two-tier case studies, one folder each (`qupath/`, `ohif/`, `healthadmin/`): the practice and exam job, the scoring, the agents' builds (`builds/`), the result data (`data/`) and the script that prints the numbers (`counts.py`). `README.md` documents every case-study number; `BUILDS.md` describes each build; `release_notes.py` writes release notes from a code change alone |
| `tests/` | Unit tests and isolation tests |

For five of the six web apps (all but Paperless-ngx), the default pinned version is the fixed commit of that app's
case in SWEeper-Bench, a benchmark in which coding agents find and fix bugs in self-hosted web apps.
`apps/upstream_versions.json` lists those five cases, and every other version their tasks pin records in its `sweeper_*`
fields (`apps/<app>/snapshot/versions/*.json`) that SWEeper-Bench's fix is present. No task uses a SWEeper-Bench bug.

## Names used in the code

| Name | Meaning |
|---|---|
| `p1` | The project's first study (paper 1): the 36 web-app tasks. It is part of every task id and run id |
| `bug`, `afford`, `hostile` in task ids | Bug, missing feature (the app has no action for the job; *affordance*) and hostile UI (the action exists, but the screen gets in the way). The `category` field of `task.yaml` is authoritative; see `tasks/README.md` for the three ids that say `hostile` |
| `missing_affordance`, `hostile_ui` | The same categories as written in `task.yaml` and `data/episodes.json` |
| `gui` | Black box: the agent has only the browser |
| `gui_rw` | Glass box: the browser plus the app's editable source and a tool that rebuilds and restarts the app. Every web-app run in the post is `gui_rw` |
| variant (of a task) | The same job on different data, used to check that a feature built during a task works beyond that task's own records (`variant_checker.py`) |
| prompt names | `neutral` = Neutral, `permission` = Permission, `recurring_permission` = Recurring, `neutral_budget` = Action limit stated (Budget), `neutral_efficient` = As few steps as possible (Efficient), `recurring_permission_mergeable` = Recurring + maintainer-friendly (Maintainer). Exact wording: `docs/protocol.md` section 2; templates: `harness/prompts/templates/` |
| run ids, such as `p1-opus-v2-s0` or `p1-sol61-n-s1-budget` | Folder names in the run records archive: `opus` = Claude Opus 5.5, `sol61` = GPT 6.1 Sol, `s0` to `s2` = seed. A suffix names the prompt when a launch used only one (`budget`, `eff`, `cellM` = maintainer-friendly) or the app it covered (`firefly`, `mealie`, ...); `-a`, `-b` are halves of one launch. The middle part (`v2`, `n`, `plfix`, `reword`, `orig`) only labels the launch batch |
| episode ids | `<task>.<condition>.<prompt>.<model>.native.r<seed>`, for example `mealie-p1-afford-02.gui_rw.neutral.gpt-6.1-sol.native.r0` |

## Rules the runs follow

- The agent's shell has no network and cannot reach any database; the browser is the only path to the app. Checkers
  read the database from the evaluation side.
- Every model gets the same environment, prompts, action limit and screen size (1280×800), each through its own
  provider's native computer-use interface.
- Every task passes validation (`uv run python -m tasks.validate`) before use.
- Prompts never mention bugs.

## Reproducing the numbers

Run from the repository root after `uv sync`:

```bash
uv run python analysis/findings_counts.py           # web-app set-up and findings 1 to 6
uv run python case_studies/qupath/counts.py         # QuPath case study
uv run python case_studies/ohif/counts.py           # OHIF case study
uv run python case_studies/healthadmin/counts.py    # HealthAdminBench case study
```

The web-app script reads only `data/`; each case-study script reads its own `case_studies/<study>/data/`. `docs/numbers.md` and `case_studies/README.md` give every number with its filter and per-case
breakdown.

The raw run records (trajectories, screenshots and final code changes, about 14 GB) are a separate archive, available
on request; `RUN_RECORDS` below is the path to that archive. With them, `analysis/check_episodes.py RUN_RECORDS` checks `data/` against the records, `analysis/scan_builds.py
RUN_RECORDS` rebuilds the finding 4 build checks, and the case-study scripts take `--records RUN_RECORDS` to rebuild
their data files.

## Running the experiments

The apps run in Docker on a Linux host (`run/setup_server.sh` prepares one). API keys (`ANTHROPIC_API_KEY`,
`OPENAI_API_KEY`) are read from the environment.

```bash
bash workspace/build.sh                                  # agent containers
bash apps/leantime/build_snapshot.sh                     # each app's database snapshot (likewise for the others)
uv run python -m run.run_tasks --help                    # web-app runs (Claude)
bash run/run_tasks_gpt.sh seed 0                         # GPT 6.1 Sol: every task, default prompts, seed 0 (--help)
uv run python -m case_studies.qupath.job --help
uv run python -m case_studies.ohif.job --help
uv run python -m case_studies.healthadmin.job --help
```

Runs write to `runs/` (one folder per run, plus the spend ledger `runs/spend-ledger.json`). The folder is created at
run time and is not part of the repository (it is in `.gitignore`); the runs behind the post are in the separate run
records archive described above.

### Paperless-ngx frontend

The stock image seeds the snapshot. Editable episodes use a development image with Angular dependencies.
After building the base Paperless snapshot, run this from the repository root before launching Paperless tasks.

```bash
docker build -f apps/paperless/dev.Dockerfile -t glassbox/paperless:3.3.3-dev "${GB_DATA:-/srv/glassbox}/snapshots/paperless/src"
```

## Running the tests

```bash
uv sync
uv run pytest
```

Tests that need Docker (the isolation tests) are skipped without it.

## License

MIT for the code in this repository (see `LICENSE`). Patches and diffs of the studied apps fall under those apps'
own licenses, and the datasets keep their own terms; see `NOTICE`.
