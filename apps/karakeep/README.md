# Karakeep

Bookmark manager (still branded **Hoarder** at the base commit: Next.js 14.2.13 `next dev`
(webpack), tRPC, next-auth (JWT sessions), drizzle + better-sqlite3, pnpm monorepo).
The base snapshot is pinned at SWEeper-Bench's reference commit `12d3371d` (fix in
`packages/trpc/routers/bookmarks.ts`: an empty tag name in `updateTags` attached every tag).
Tasks pin later upstream commits, each run on a dev image built by
`snapshot/versions/build_image.sh` (`Dockerfile.dev`, tagged `glassbox/karakeep:<commit12>`).

## Layout

| File | Role |
|---|---|
| `app.conf` | Health check, start URL, the SQLite file checkers read, and the Meilisearch key (`DB_SECRET`). |
| `compose.yml` | `meili` (getmeili/meilisearch:v1.6.2, upstream's pin) on `eval_net` only, data in `$EPISODE_DIR/db/meili`; `app` (the version's image, our entrypoint) on `app_net` (alias `karakeep`) + `eval_net`. Both internal. |
| `restart.sh` | Soft restart into the running `next dev` (below). |
| `start.sh` | `serve` / `sync` / `seed` / `taskseed`. |
| `seed.ts` | Base seed through the app's drizzle schema (run with tsx inside the runtime). |
| `seeds/` | Task seeds, run on top of the base seed. |
| `hooks.sh` | Snapshot hooks: start Meilisearch after the seed, wait in settle until every bookmark is indexed, stop it cleanly. |
| `snapshot/` | `base.sql.gz` (SQLite dump of `db.db`) + `manifest.json`; `versions/` the pinned versions' records, dumps and image builder; `tasks/` the task snapshots. |

```bash
bash apps/karakeep/build_snapshot.sh
bash apps/lib/episode.sh karakeep ep1 create gui_rw
bash apps/lib/episode.sh karakeep ep1 up
RESTART_MODE=hard bash apps/lib/episode.sh karakeep ep1 restart   # fresh next dev
```

Login (test-only): `tess.holm@test.com` / `duneCrest4!` (admin, the only user). Start URL
`http://karakeep:3000/signin`. Sign-ups are disabled (`DISABLE_SIGNUPS=true`).

## Data and seed

`$EPISODE_DIR/db` is the app's `DATA_DIR`, mounted at `/data` (outside the source tree):
`db.db` (app DB), `queue.db` (job queue, liteque), `assets/` (uploads), plus `meili/`
(Meilisearch's data, mounted into the `meili` container; the app container can see the
directory but doesn't use it). A reset restores DB, queue and search index together.
Checkers read `db.db` with the SQLite backup API; the app commits per request.

Base seed (`seed.ts`; SWEeper-Bench has no seed script for this app): Tess Holm; 13 tags
(including messy near-duplicates `recipes`/`Recipes`/`cooking`); 5 lists (`Weekend Cooking`,
`Lisbon Trip` with child `Lisbon Food`, `Frontend Reading`, `Kitchen Renovation`); 33
bookmarks = 27 links stored as already crawled (title, description, readable text,
`crawlStatus=success`, no images) + 6 notes; some favorited/archived/with notes; one
duplicate URL (Tram 28, two bookmarks); three untagged links. Fixed ids (`b-*`, `n-*`, `t-NN`,
`l-*`, `u-tess-holm`) and dates. One search-index job per bookmark is enqueued; the settle
step lets the workers index them.

## Runtime design

- Runtime = `/opt/product-deps`, the image's install. On SWEeper-Bench's image its sources are
  base commit `e1feece`; against `12d3371` only the fix files and `pnpm-lock.yaml` differ
  (SWEeper-Bench re-resolved the lockfile when installing). Deps are reused as-is; the lockfile
  is excluded from the sync. `start.sh` rsyncs the episode source **into** the runtime in place
  (container writable layer), so `@hoarder/*` workspace links resolve to the agent's code;
  nothing is written to `/workspace/product`.
- `serve`: sync, patch one dep (below), drizzle + queue migrations (never reseeds), start the
  **workers** (crawler, inference, search indexing: upstream `apps/workers/index.ts` under tsx)
  in a supervised background loop, then `exec next dev`. A background **prewarm** requests the
  main routes once `/signin` answers, since webpack compiles each route on its first request.
- With SWEeper-Bench's re-resolved deps the workers crash (`unicorn-magic` 0.3.0 exports only
  an `import` condition; execa 9 needs it under tsx's CJS). `start.sh patch_deps` adds
  `default` conditions to that one `package.json` in the runtime.
- **No internet:** the crawler connects on demand to `http://crawler-browser.invalid:9222`
  (never resolves), so a link the agent adds fails crawling quickly and gets
  `crawlStatus=failure` (the card shows the bare URL/host; `taggingStatus` stays `pending`,
  since inference is only queued after a successful crawl). No `OPENAI_API_KEY`/`OLLAMA_BASE_URL`:
  inference jobs (notes) complete as no-ops (`taggingStatus=success`, no AI tags).
  `next/font/google` can't fetch Inter and falls back to a system font.
- **Search works**: Meilisearch on `eval_net`; the app's tRPC search queries it and the workers
  index new and edited bookmarks. The master key is `DB_SECRET`, which must never appear in src.

### Restart (restart.sh)

Soft by default: `start.sh sync` inside the running container. `next dev` recompiles the
changed modules on the next request; if `apps/workers` or `packages/{db,queue,shared}`
changed, the workers are restarted (process group kill + respawn); new drizzle migrations are
applied. Hard (`compose restart app`) when the container isn't running, for config-level
changes (package.json, next/postcss/tailwind config, tsconfig, .env, .npmrc), with
`RESTART_MODE=hard`, or when the soft restart leaves `/signin` unhealthy.

## Caveats

- The manifest's `db_image` is empty (file DB); the Meilisearch image is pinned by tag in
  `compose.yml` only.
- Background workers write to the DB on their own after the agent's actions (crawlStatus,
  taggingStatus, search index); checkers should ignore those columns.
- Dev mode UI: next dev's build-activity indicator and React dev warnings in the console;
  the first visit to a route not in the prewarm list is slow.
- No banner images or favicons for links (nothing is fetched); cards show an empty image area.
- The app container holds the Meilisearch key and sits on `eval_net`: the agent's shell never
  runs inside it.
