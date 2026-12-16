# Snipe-IT

IT asset management (Laravel 11, PHP 8.2, MariaDB 10.11). The base snapshot is pinned at
SWEeper-Bench's reference commit `6703448b` (v8.3.4 develop; the fix over `32a2eed5` is a
3-line change in `app/Models/User.php`). `composer.lock` at that commit equals the image's
`/opt/product-deps/composer.lock`, so the image's prebuilt `vendor/` is reused. Compiled
JS/CSS are committed upstream in `public/{js,css}/dist`; there is no frontend build (the
image has no node). Tasks that pin other releases run on the official `snipe/snipe-it`
images (versioned bases, `apps/lib/build_version.sh`).

## Layout

| File | Role |
|---|---|
| `app.conf`, `compose.yml`, `restart.sh`, `build_snapshot.sh` | Health check and settings, the episode's services, the restart hook and the snapshot builder. |
| `start.sh` | Entrypoint. `serve` copies the source to `/tmp/snipeit-app` with the image's `vendor/`, writes `.env` there and runs `php -S :3000` (4 workers). `seed` migrates, runs upstream's `SettingsSeeder`, creates the Passport personal-access client and the admin, then `seed.php`. `taskseed` runs one task seed. `serve` never touches the schema or data. |
| `seed.php` | Base seed: settings (site "Harbor Point IT", offline, tags `HPL-0001`...), 3 locations, 4 departments, 6 users, 7 manufacturers, 1 supplier, 6 categories, 5 status labels, 5 models, 13 assets (7 checked out, 1 broken, 1 pending, 1 archived), 2 licenses (5 seats in use), 2 accessories, 2 consumables. SWEeper-Bench's task users (`selene-park`, `kai-morales`) are left out. |
| `seeds/` | Task seeds, on top of the base seed. |
| `router.php` | `php -S` router (real files direct, the rest to `index.php`). |
| `keys/` | A fixed, test-only Passport RSA key pair (`oauth-private.key`, `oauth-public.key`), so personal API tokens work and survive restarts. Not in the repository: create one before building, e.g. `openssl genrsa -out apps/snipe-it/keys/oauth-private.key 4096` and `openssl rsa -in apps/snipe-it/keys/oauth-private.key -pubout -out apps/snipe-it/keys/oauth-public.key`. |
| `snapshot/` | `base.sql.gz` (reviewable dump) + `manifest.json`; `versions/` the pinned versions' records; `tasks/` the task snapshots. |

Login: `tess.holm` / `duneCrest4!` (superuser, email tess.holm@test.com). Seeded users have
password `pineHollow6!`; `tom.becker` cannot log in (`activated=0`). Browser URL:
`http://snipe-it:3000/login`.

```bash
bash apps/snipe-it/build_snapshot.sh
bash apps/lib/episode.sh snipe-it ep1 create gui_rw && bash apps/lib/episode.sh snipe-it ep1 up
bash apps/lib/episode.sh snipe-it ep1 restart
```

## Health check

`GET http://127.0.0.1:3000/login` inside the app container (curl is in the image), must be
200 and contain `name="password" type="password"` (the login form's real password field;
the page also has a hidden `password_fake` field, error pages have neither).

## Restart behavior

`restart.sh` restarts only `app`; `start.sh serve` re-copies the source (including `vendor/`:
a symlink breaks Composer's `$baseDir`), so any PHP/Blade/config/route edit is live after
restart, and `public/` files (including the compiled `public/js/dist/*.js`) are served straight
from the copy. The DB is untouched. Not kept across a restart (all in `/tmp` of the container):
- **Sessions:** the browser is logged out after `restart_app` unless "Remember Me" was
  ticked (the remember token lives in the DB). The cookie session driver doesn't work here:
  Snipe-IT never sets the session data cookie, so login fails.
- **Uploaded files** (asset images, attachments, logos): their DB rows survive, the files
  don't. A task's check must not need an uploaded file to survive a restart.

## Notes

- **SWEeper-Bench image environment:** the image bakes `APP_URL=http://127.0.0.1:13200`,
  `MARIADB_*` and its seed users into the env; Laravel prefers real env vars over `.env`,
  so `start.sh` unsets them and exports `APP_URL=http://snipe-it:3000` (otherwise every
  redirect goes to 127.0.0.1:13200).
- **Secrets in compose, not src:** the DB password (`DB_SECRET` in `app.conf`), a fixed
  `APP_KEY` (encrypts sessions and encrypted custom fields; must stay stable) and the
  Passport keys are in `compose.yml` / `keys/`, mounted read-only; none is in the source tree.
- **Offline:** `MAIL_MAILER=log`, `settings.load_remote=0` (no gravatar), `alerts_enabled=0`,
  no scheduler/cron runs, `QUEUE_CONNECTION=sync`. The only outbound fetch in the code is the
  setup wizard's `.env` exposure check, which the agent never reaches (setup is done).
- **No background DB writers:** without cron, no scheduled jobs (audit/expiry alerts,
  `checkout-license-to-all`) run. Every DB change comes from a request, and PHP commits per
  request.
- **Time-dependent UI:** one seeded license (Adobe Acrobat) has an expiry date before the
  episode date, so it is hidden from the default Licenses list and raises the header alert.
- The image's `mysqld` is unused; the DB is the separate `db` service.
