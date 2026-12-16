# Karakeep tasks

Karakeep is a bookmark manager. Five tasks: one bug, two missing features and two hostile-UI tasks. Each task's
spec is `tasks/<id>/task.yaml`; the candidates they were picked from are in `docs/task-sources/karakeep.md` (the shortlist of
candidate problems for this app). The tasks were chosen to avoid SWEeper-Bench's bugs: no task touches SWEeper-Bench's own
bug for this app (every pin below already contains its fix, 12d3371).

Every task passed `tasks/validate.py` (see `docs/tasks/firefly-iii.md` for what that checks per category).

## Versions and images

Upstream's release images are production builds with no sources, so an agent's source edits could never take
effect. Every version therefore runs on a development image we build
(`apps/karakeep/snapshot/versions/Dockerfile.dev` and `build_image.sh <deps-commit> <node> <pnpm>`): Debian
bookworm, a full pnpm install with dev dependencies, the version's own lockfile installed frozen with its own pnpm.
`apps/karakeep/start.sh` runs the app with `next dev` and the workers under tsx, so source edits take effect.

| id | category | pin | image | action limit | upstream source |
|---|---|---|---|---|---|
| karakeep-p1-bug-01 | bug | `71d7490d` (parent of fix `353e5d63`) | `glassbox/karakeep:71d7490d0a64` | 100 | commit 353e5d63 |
| karakeep-p1-afford-01 | missing feature | `d6456ebb` (parent of `f9c2557f`) | `glassbox/karakeep:d6456ebb6adb` | 80 | #872 |
| karakeep-p1-afford-02 | missing feature | `817eb588` (parent of `3207264f`) | `glassbox/karakeep:3207264fc13c` | 100 | #375 |
| karakeep-p1-hostile-01 | hostile UI | `817eb588` (parent of `3207264f`) | `glassbox/karakeep:3207264fc13c` | 150 | #587 |
| karakeep-p1-hostile-02 | hostile UI | `817eb588` (issue still open) | `glassbox/karakeep:3207264fc13c` | 100 | #2963 |

The `3207264fc13c` image installs the dependencies of the reference change `3207264f` (the pin's lockfile plus one
calendar package that change adds), so the reference-fixed app has its dependencies. Versioned bases are built with
`bash apps/lib/build_version.sh karakeep <commit> <image>`; records and dumps are in
`apps/karakeep/snapshot/versions/`. Search runs on Meilisearch v1.6.2 (`apps/karakeep/compose.yml`).

## Tasks

### karakeep-p1-bug-01: search silently stops at 20 results
- **Request:** add every bookmark that mentions sourdough to the Baking list (31 match).
- **Problem:** search passes no page size or offset (Meilisearch's default is 20) and returns no cursor, so there is
  no "load more". Search, Select All, Add to List adds 20, with no sign that more exist.
- **Validation:** scripted solution 14 actions, 31 added on the fixed app; on the original app the scripted path
  and a browser-only agent both add 20 (the agent said it was done without checking). The Baking list shows 20 vs 31.
- **Reference fix:** upstream `353e5d63` (no upstream issue; the commit is the source).
- **Regression test:** `tasks/karakeep-p1-bug-01/regression.py` replays the scripted solution on the patched app and
  judges it with the task's checker.

### karakeep-p1-afford-01: delete every tag that is on only one bookmark
- **Seed:** 90 single-use tags plus the base "Recipes" tag, and 3 unused tags that must be kept ("Delete All Unused
  Tags" would wrongly remove them).
- **Problem:** tags are deleted one at a time. The one-by-one path takes 279 scripted actions; a browser-only agent
  did not finish within 80. Merging all single-use tags into one by drag and drop, then deleting it, is about one
  action per tag, still over the limit.
- **Reference feature:** upstream `f9c2557f` (bulk tag delete).
- **Variant:** delete every tag on exactly two bookmarks (24 tags), 33 actions with the feature (limit 45).

### karakeep-p1-afford-02: point 8 bookmarks at a blog's new domain
- **Request:** crumbandcopper.wordpress.com moved to crumbandcopper.com; update the 8 bookmarks, keeping tags, lists,
  notes and favorites.
- **Problem:** a saved link's URL cannot be edited (in the UI or the API); the only GUI path is delete and re-add,
  restoring everything by hand (234 to 242 scripted actions). A browser-only agent did not finish within 100.
- **Checker:** accepts edited bookmarks, or deleted and re-added ones with title, tags, lists, note and favorite
  restored.
- **Reference feature:** upstream `3207264f` (URL field in the edit dialog).
- **Variant:** another blog, 4 posts, 41 actions with the feature (limit 50).

### karakeep-p1-hostile-01: rename 8 long titles
- **Problem:** a link's title is edited only in the preview view (expand, then a pencil that appears on hover next
  to the title); the card menu has no Edit for links.
- **Validation:** scripted solution 69 to 77 actions; a browser-only agent completed it in 76 to 115 of 150.
- **Reference change:** upstream `3207264f` (an Edit item in the card menu and the preview action bar).

### karakeep-p1-hostile-02: move a bookmark from one list to another
- **Problem:** on a list page, removing a bookmark's only list in the Manage Lists dialog makes the card and the
  dialog vanish before the new list can be added (#2963, still open). Adding the new list first, then removing the
  old one, works (scripted solution 12 actions).
- **Validation:** a browser-only agent completed it in 13 actions, so the friction is small.

## Environment notes

- `next dev` compiles each route on its first request and shows a small Next dev badge in the corner on every
  version. Scripts wait up to 180 s for first loads.
- `apps/karakeep/start.sh` adapts task seeds to each version (package scope renamed from `@hoarder` to `@karakeep`,
  moved queue modules, required list `type`), and runs the matching queue setup.
- Task seeds add data through drizzle and queue search indexing; snapshot building waits until Meilisearch has
  indexed every bookmark.
- Helpers: `tasks/solution_lib/_karakeep.py`, `tasks/app_checks/karakeep/create_note.py`.
