# Mealie

Recipe manager: Python FastAPI + SQLAlchemy 2 / alembic backend, a Nuxt SPA generated to static
files and served by the same FastAPI process. PostgreSQL 16. The base snapshot is pinned at
SWEeper-Bench's reference commit `416d7525` (backend-only fix over the buggy `fcd4854c`:
`mealie/db/models/_model_base.py` + a test); `poetry.lock` is byte-identical to the image's
venv, and `frontend/` is unchanged between the two commits. Most tasks pin other releases and
run on Mealie's official images (versioned bases, `apps/lib/build_version.sh`).

## Layout

| File | Role |
|---|---|
| `compose.yml` | `db` (postgres:16.15-alpine) on `eval_net` only; `app` (the version's image, our entrypoint) on `app_net` (alias `mealie`) + `eval_net`. Both internal. |
| `start.sh` | App entrypoint. `serve`: pick the frontend build matching `frontend/` (the pristine one, a cached one, or rebuild), then `uvicorn` on :9000 (API + SPA, one port). `seed`: alembic migrate + base seed. `taskseed`: one task seed. Never drops or reseeds the DB. Also `build`, `build-into`, `fe-hash`. |
| `seed.py` | Base seed through the API: renames Mealie's default admin and sets a test password, adds 3 recipes. SWEeper-Bench's task data (recipes with notes) is left out. `seeds/_base_seed.py` is the same data for versioned bases. |
| `seeds/` | Task seeds (through the API, `seeds/_lib.py`), on top of the base seed. |
| `restart.sh` | `nuxt generate` if `frontend/` changed (else a hash check), restart only `app`, wait for health; fails fast with the traceback if uvicorn exits. |
| `build_snapshot.sh` | Builds `/srv/glassbox/snapshots/mealie/{src,db,deps}` and `snapshot/{base.sql.gz,manifest.json}`. `DEPS_ONLY=1` runs just the deps/pristine-build part (no compose stack). |

Episode dir: `src/` (agent-visible source), `db/pg/` (Postgres datadir), `db/data/`
(Mealie's `DATA_DIR`: JWT `.secret`, recipe images, backups, log; app state, so it is
reset with the DB and never in `src/`), `fe/` (frontend build after agent edits; created
on demand). The snapshot's `deps/` is shared read-only by all episodes:

| deps/ | Why |
|---|---|
| `node_modules/` | The SWEeper-Bench image runs `yarn install && yarn generate` and then deletes the frontend dir, node_modules included. Installed once with network (`yarn install --frozen-lockfile` in that image) and reused while `yarn.lock` matches. |
| `pylib/` | `psycopg2-binary==2.9.6` (poetry.lock version). It is an optional extra, so the image's venv (`poetry export --only main`) has no Postgres driver. On `PYTHONPATH`. |
| `frontend-dist/` + `frontend.sha256` | `nuxt generate` of the snapshot's `frontend/` (offline, `--network none`), and the input hash. If an episode's `frontend/` hashes the same, this build is served and nothing is compiled. |

Versioned bases on official images keep their own deps in the snapshot (`appdeps/`): the Node
runtime of the version's frontend builder stage, its `node_modules`, and the image's own
prebuilt SPA (see `build_snapshot.sh`).

The base seed renames Mealie's default admin (`changeme@example.com` / `MyPassword`, which then
fails with 401) and gives it a test password, so the login page does not advertise the defaults
(`is_first_login`). Task seeds rename it to Tess Holm (`seeds/_lib.py`).

```bash
DEPS_ONLY=1 bash apps/mealie/build_snapshot.sh   # deps + pristine build
bash apps/mealie/build_snapshot.sh
bash apps/lib/episode.sh mealie ep1 create gui_rw && bash apps/lib/episode.sh mealie ep1 up
bash apps/lib/episode.sh mealie ep1 restart
bash apps/lib/episode.sh mealie ep1 destroy
```

## State that is not (only) in the DB (for checkers)

- Everything user-facing (recipes, ingredients, notes, shopping lists, meal plans, users,
  groups, timeline events of recipe edits) is written to Postgres synchronously, committed per
  request, so an eval-side `psql` sees it at once.
- Files in `DATA_DIR` (`$EPISODE_DIR/db/data`), not the DB: recipe images and assets, user
  avatars, backups/exports. A checker about images reads that directory from the eval side.
- After the response: `EventBusService.dispatch` publishes notifications/webhooks through
  FastAPI `BackgroundTasks` (apprise; no internet here, so they fail). No user data rows.
- Scheduler (in-process, first run delayed: every 5 min / 1 h / 24 h): webhooks, locked-user
  reset (hourly), and daily purges, mealplan timeline events, `delete_old_checked_list_items`.
  Only the hourly/daily ones change data; an episode under an hour sees at most the
  `locked_user_reset` (unlocks users locked out by failed logins) if it runs past 1 h.
- In-memory: `lru_cache` on settings, translator, password hasher (config only, no user data).
- Browser-only (localStorage, never reaches the server): recipe sort/print preferences,
  shopping-list "view by label", timeline order. Tasks must not depend on these.

## Caveats

- **Frontend rebuilds are slow**: every `frontend/` change runs a full `nuxt generate` on
  restart (`build.parallel` is forced off by the generate CLI). Python-only restarts are fast.
- A failed frontend build leaves the old app running, so Python edits made in the same step
  are not applied until the build passes.
- `nuxt generate` puts its build dir in `node_modules/.cache/nuxt`; with node_modules
  read-only and symlinked, `start.sh` overrides `static.cacheDir` via a wrapper config
  (`glassbox.nuxt.config.js`, written only into the build copy in `$EPISODE_DIR/fe/work`).
- `ALLOW_SIGNUP=true` (as in SWEeper-Bench), `API_DOCS=false` (Swagger would offer an API path
  in the browser; it would also need a CDN). Both are set in `start.sh`.
