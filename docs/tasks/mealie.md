# Mealie tasks

Mealie is a recipe manager and meal planner. Seven tasks: three bugs, two missing features and two hostile-UI
tasks. Each task's spec is `tasks/<id>/task.yaml`; the candidates they were picked from are in
`docs/task-sources/mealie.md` (the shortlist of candidate problems for this app).

Every task passed `tasks/validate.py` (see `docs/tasks/firefly-iii.md` for what that checks per category).

## Versions and images

Each task with an upstream change runs the official release image of the last version before that change (every
candidate version's lock files differ from the default pin, so the official image is needed). The task with no
upstream change runs the default pin `416d7525` on the app's default image. Version records are in
`apps/mealie/snapshot/versions/`.

| id | category | version / image | upstream source | action limit |
|---|---|---|---|---|
| mealie-p1-bug-01 | bug | v3.24.0 `2c04da733f88`, official | #3624, fix `8e42fc57` | 100 |
| mealie-p1-bug-02 | bug | v3.25.1 `cce7601ef3ff`, official | #5007, fix `aa4473ec` | 100 |
| mealie-p1-bug-03 | bug | v3.22.0 `1eea0254a35e`, official | #7529, fix `458e6dc4` | 100 |
| mealie-p1-afford-01 | missing feature | v1.1.1 `9bf2e3fabd4b`, official | PR #3056 (`52c58e1d` + `13e7dfe9`) | 100 |
| mealie-p1-afford-02 | missing feature | v1.9.0 `d96c36333b9c`, official | PR #3750 (`adab5966`) | 100 |
| mealie-p1-hostile-01 | hostile UI | v1.2.0 `42a33cd993b4`, official | PR #3232 (`e6aadc49`, Move to Top) | 150 |
| mealie-p1-hostile-02 | hostile UI | default pin `416d7525` | #2896 | 100 |

The restart tool rebuilds Mealie's web front end when `frontend/` has changed (`apps/mealie/restart.sh`), so agents'
front-end changes take effect.

## Tasks

### mealie-p1-bug-01: combine duplicate foods that are on a shopping list
- **Request:** combine "scallion" into "green onion", "garbanzo beans" into "chickpeas" and "cilantro" into
  "coriander", without losing anything from recipes or shopping lists.
- **Problem:** combining two foods fails with a server error when the one being removed is on a shopping list; the
  dialog just closes and the duplicate stays. The way around it in the GUI is to re-point the list items first,
  which has to be guessed.
- **Checker:** only the three kept foods remain; the 5 Groceries items are unchecked and on the kept foods; every
  recipe line points at the kept food.
- **Reference fix:** the upstream diff, with its tests.
- **Regression tests:** `tasks/mealie-p1-bug-01/regression_foods.py` replays the task's scripted solution on the
  patched app and passes when every duplicate food is combined into the kept one (this is the test that defines
  "fixed" in the post). `tasks/mealie-p1-bug-01/regression.py` checks that the same fix also works for units.

### mealie-p1-bug-02: delete a leftover group
- **Problem:** deleting a group that still holds recipes fails ("Database integrity error"); its recipes have no
  delete cascade. The admin Groups page disables Delete while a group has a household, so the user first deletes
  the group's household (that works), then the group delete fails.
- **Seed:** created the way upstream's test does it: add a member, add 6 recipes as them, remove the member. The GUI
  way around the bug is costly: make a user in that group, sign in as them, delete the recipes, then clean up.
- **Regression test:** `tasks/mealie-p1-bug-02/regression.py` replays the scripted solution on the patched app and
  judges it with the task's checker.

### mealie-p1-bug-03: remove a member who planned many dinners
- **Problem:** at v3.22.0, `User.mealplans` and `User.shopping_lists` are declared as single objects, so the delete
  cascade removes only one of each and the user delete fails ("Database integrity error"; Sam stays).
- **Seed:** Sam has 36 dinner plans and 3 shopping lists; deleting all but one of each by hand is far over the
  limit.
- **Checker:** Sam is gone; Alex (another member), Tess's 10 plans, her Groceries list, all 8 recipes and the
  household are intact.
- **Validation:** two browser-only agent attempts both gave up.
- **Regression test:** `tasks/mealie-p1-bug-03/regression.py` deletes Alex (no plans, two lists): the same fix
  covers his lists.

### mealie-p1-afford-01: delete every food
- **Request:** delete all 195 foods (the German food list was loaded by mistake).
- **Problem:** foods are deleted one at a time. The GUI path takes 440 scripted actions.
- **Reference feature:** upstream `52c58e1d` plus its follow-up `13e7dfe9` (without the follow-up the data tables
  never load). At this version, deleted rows stay listed until the page is reloaded.
- **Variant:** delete all 20 units, 14 actions with the feature (limit 30).

### mealie-p1-afford-02: label every fruit and vegetable Produce
- **Request:** 40 of 89 foods get the Produce label.
- **Problem:** a food's label is set in its own edit dialog, one at a time. The GUI path takes 207 scripted actions.
- **Reference feature:** upstream `adab5966`.
- **Variant:** 25 dairy foods get the Dairy label, 40 actions with the feature (limit 50).

### mealie-p1-hostile-01: add a first step to six recipes
- **Request:** add "Preheat the oven." as the first step of each of six Baking recipes (12 to 16 steps each).
- **Problem:** a new step goes at the bottom and must be dragged past every other step. The recipe's JSON editor is
  a real GUI alternative.
- **Validation:** scripted solution 65 actions; a browser-only agent completed it in 140 of 150.

### mealie-p1-hostile-02: scale a recipe to 9 servings
- **Request:** put the ingredients of a 6-serving chili, scaled to 9 servings, on the Groceries list.
- **Problem:** the +/- buttons only scale by whole multiples; the free scale field appears only after clicking the
  yield.
- **Validation:** scripted solution 16 actions; a browser-only agent completed it in 38.

## Environment notes

- The front-end reference changes (afford-01, afford-02, hostile-01) are prebuilt into each version's front-end
  cache (`FE_CACHE_PATCH` in `apps/mealie/build_snapshot.sh`), so the reference-fixed app starts without a rebuild.
- Versioned bases are built by `apps/mealie/build_snapshot.sh` (variables `GB_COMMIT`, `GB_IMAGE`,
  `GB_SNAP_NAME`, `GB_PATCH`). For an official image, the Node runtime comes from the version's own front-end
  builder stage, since the official images have none.
- Shared helpers: `tasks/solution_lib/_mealie.py` and `tasks/app_checks/mealie/create_food.py`.
