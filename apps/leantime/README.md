# Leantime

Project management app (PHP 8.3, Laravel components, MariaDB 10.11). Pinned at SWEeper-Bench's
reference commit `73286318` (one-file PHP fix over the buggy `8a5c4e00`; no dependency
changes, so the image's prebuilt `vendor/` and frontend bundle match).

## Layout

| File | Role |
|---|---|
| `compose.yml` | `db` (MariaDB) on `eval_net` only; `app` (SWEeper-Bench image, our entrypoint) on `app_net` + `eval_net`. Both networks internal. |
| `start.sh` | App entrypoint. `serve` copies the source into `/tmp` with the prebuilt deps and runs `php -S :3000`. `seed` installs Leantime and loads the base seed; `taskseed` runs one task seed. Never drops or reseeds the DB. |
| `seed.php` | Base seed: install + admin `tess.holm@test.com`. SWEeper-Bench's task-specific projects are left out. |
| `seeds/` | Task seeds (`seed_runner.php` runs one), on top of the base seed. |
| `restart.sh` | Restarts only `app`, waits for the login page, prints the log tail on failure. |
| `build_snapshot.sh` | Builds `/srv/glassbox/snapshots/leantime/{src,db}` and `snapshot/{base.sql.gz,manifest.json}`. |
| `../lib/episode.sh` | `create / up / restart / reset / down / destroy` for one episode. |

```bash
bash apps/leantime/build_snapshot.sh                   # once
bash apps/lib/episode.sh leantime ep1 create gui_rw    # copy snapshot source + DB
bash apps/lib/episode.sh leantime ep1 up               # start, wait for health
bash apps/lib/episode.sh leantime ep1 restart          # what restart_app calls
bash apps/lib/episode.sh leantime ep1 reset            # back to the snapshot
bash apps/lib/episode.sh leantime ep1 destroy
```

## Caveats

- **Frontend edits don't take effect.** JS/CSS come from the image's prebuilt bundle, so
  an agent editing `public/assets` or frontend sources sees no change after restart.
  The problems the Leantime tasks are built on are in PHP and Blade templates.
- **The app container holds DB credentials and sits on `eval_net`.** The app needs them to
  work, so the agent's shell never runs inside the app container: it runs in the workspace
  container, and `restart_app` runs `restart.sh` from the host. The episode source tree has no
  DB credentials: `start.sh` writes `.env` only into the runtime copy in `/tmp`.
