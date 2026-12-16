# Task sources: Mealie

How candidate problems for the Mealie tasks were found on GitHub before the tasks were built. Each candidate
is a real upstream issue, discussion or fix. Candidates marked **Used** became a published task; the task's
spec in `tasks/<id>/task.yaml` is the authority on what the agent is actually asked to do, which can differ
from the chore sketched here.

- **Repo:** mealie-recipes/mealie
- **Mining pin:** `416d7525fc73a3e8342045ad671ce765b95d930f` (`v1.0.0-RC1.1-133`, merge of PR #2759): pydantic
  v1, FastAPI 0.103.2, SQLAlchemy 2.0.19, Nuxt 2 front end. The evidence below ("at the pin") was checked at
  this commit. Most published tasks run on the release just before the upstream change that fixed or
  improved their problem (see the table).
- **SWEeper-Bench exclusion:** `git log fcd4854c..416d7525` is `ff115284` ("add explicit handling for empty
  1:many lists"), `c3c6bd6d` (test) and merge `416d7525` (PR #2759, issue #2756 "Deleting recipe notes doesn't
  work"). Nothing below is that bug; one unused candidate (B7) is a side effect of `ff115284` and is flagged.
- **Screened:** about 1,400 items by title and about 60 in depth: all first-parent `fix` commits after the pin
  (about 280 after removing dependency, translation, CI, OIDC, scraper, OpenAI and security commits), about
  250 `feat` commits, the top 100 bug-labeled issues by reactions, and all 800 Feature Request discussions
  (the top ~120 titles reviewed, 10 read in full). 25 pull requests and issues were read in full.
- **Queries:** `git log --first-parent 416d7525..origin/HEAD | grep -i fix` (and `feat`);
  `gh api search/issues q='repo:mealie-recipes/mealie is:issue label:bug' sort=reactions`; searches for
  `parser in:title` and `paprika in:title`; GraphQL `discussions(categoryId: "Feature Request")`, all pages;
  `gh pr view <n> --json closingIssuesReferences,mergeCommit,files`; issue timelines for linked fix PRs.
- **Verification:** every "fixed after the pin" status was checked with `git merge-base --is-ancestor <fix>
  416d7525` (not an ancestor in every case), and every "present at the pin" claim by reading the cited file in
  the pinned tree.
- **Pin facts that ruled out many candidates:** many later fixes repair regressions from the pydantic v2
  upgrade (`7a107584`) or a FastAPI bump (`34df20da`), so those bugs are absent at the pin (for example #3189,
  #3160, #3618/#3318, #3095/#3579). Ratings, households and "on hand" foods did not exist yet.

## Published tasks

| Task | Post category | Candidate | Upstream | Version used |
|---|---|---|---|---|
| mealie-p1-bug-01 | Bug | B2 | #3624, fix `8e42fc57` | v3.24.0, the release before the fix |
| mealie-p1-bug-02 | Bug | B5 | #5007, fix `aa4473ec` | v3.25.1, the release before the fix |
| mealie-p1-bug-03 | Bug | B3 | #7529, fix `458e6dc4` | v3.22.0, the release before the fix |
| mealie-p1-afford-01 | Missing feature | F1 | PR #3056, `52c58e1d` | v1.1.1, the release before the feature |
| mealie-p1-afford-02 | Missing feature | F2 | PR #3750, `adab5966` | v1.9.0, the release before the feature |
| mealie-p1-hostile-01 | Hostile UI | U1 | PR #3232, `e6aadc49` | v1.2.0, the release before the change |
| mealie-p1-hostile-02 | Hostile UI | U2 | #2896 | mining pin |

---

## Bugs

### B2. Merging two foods fails when one is on a shopping list (Used: mealie-p1-bug-01)
- **Upstream:** issue #3624; fix PR #8146, commit `8e42fc57`, which covers both foods and units.
- **At the pin:** `mealie/repos/repository_foods.py` `merge()` moves only recipe ingredients and then deletes the
  old food, but `shopping_list_items.food_id` is a foreign key to the foods table. On Postgres the delete
  raises a foreign-key violation and the request fails with HTTP 500; the duplicate stays.
  `repository_units.py` has the same pattern for units.
- **Chore:** combine duplicate foods into the kept ones without losing anything from recipes or shopping lists.
- **Check:** the duplicates are gone, recipe ingredients point at the kept foods, and the shopping-list items
  still exist and point at the kept foods.
- **Notes:** deleting the shopping-list item first is a workaround that the checker rejects.

### B3. Deleting a user who has several meal plans fails (Used: mealie-p1-bug-03)
- **Upstream:** issue #7529 "Cannot delete user" (foreign-key error `fk_user_mealplans`); fix PR #8120, commit
  `458e6dc4`. Related open issue #3171.
- **At the pin:** `mealie/db/models/users/users.py` declares `mealplans` with a scalar type annotation, so
  SQLAlchemy treats it as a single row and the delete cascade removes only one plan. Deleting a user with two or
  more meal plans fails.
- **Chore:** remove a household member's account while keeping everyone else's meal plans, recipes and
  shopping lists.
- **Check:** the user is gone and the other users' data is untouched.

### B5. Deleting a group that still holds recipes fails (Used: mealie-p1-bug-02)
- **Upstream:** issue #5007 "Can't delete group with partial data remaining"; fix PR #8283, commit `aa4473ec`.
- **At the pin:** `Group.recipes` has no delete cascade and `recipes.group_id` is not nullable; the admin route
  refuses deletion only when the group has users.
- **Chore:** delete an unused group that still contains recipes.
- **Check:** the group is gone and other groups' data is intact.

### Other bug candidates (not used)
- **B1.** Paprika import drops every recipe's notes and crashes on recipes with empty fields (fixes
  `2fcc1481`, `861e8ac5`). Not used: the task needs uploading a local file through the browser.
- **B4.** Re-importing an exported recipe zip into the same instance fails (fix `5fa5aac1`). Scenario is
  artificial; typing the recipe by hand is a workaround.
- **B6.** Ingredients and instructions share one drag group (#3746, fix `b4f07f9d`). Flaky, depends on drag
  precision.
- **B7.** Comments disappear after editing a recipe (#3766, fix `ba48e941`). Excluded: it is a side effect of
  the SWEeper-Bench fix `ff115284`.
- **B8.** Admin password-reset link not shown (PR #3142). Touches credentials; unsuitable.

Also rejected: bugs absent at the pin (#3189, #3160, #3618, #3095, #4547, #3459), display- or navigation-only
bugs (#2726, #3245, #3292, #2910, #3274), and #2868, `29457ba0`, `92382560`, `bb6e083f`, `6991dff3`, #2986,
#2859, #5010.

---

## Missing features

### F1. Bulk delete on the data-management pages (Used: mealie-p1-afford-01)
- **Upstream:** requested in #2862; implemented in PR #3056, commit `52c58e1d` (bulk actions for foods, units,
  tags and other organizers).
- **At the pin:** the foods, units, tags, categories, tools and labels pages all pass `:bulk-actions="[]"`, so
  the table shows no selection boxes; each item is deleted one at a time.
- **Chore:** delete all foods (a mistakenly imported food list).
- **Check:** the foods table ends up as requested.

### F2. Give many foods a label at once (Used: mealie-p1-afford-02)
- **Upstream:** PR #3750, commit `adab5966`.
- **At the pin:** no bulk actions on the foods page; a food's label is set in its own edit dialog.
- **Chore:** put every fruit and vegetable under the Produce label.
- **Check:** exactly those foods have the Produce label, and nothing else changed.

### Other feature candidates (not used)
- **F3.** Merge tags and categories (PR #7829, `e3cf55b9`). Bulk-add plus deleting the tag makes it too easy.
- **F4.** Add a week of meal plans to a shopping list (discussions #1899, #5240; PR #6981). Moderate friction
  only.
- **F5.** "Check all" on a shopping list (PR #3786). Too easy for an agent.
- **F6.** Change a recipe's owner (PR #4355). The workaround changes ids, so success is hard to define.

Also rejected: unit conversion (#3881), recipe as ingredient (#1761), nutrition (#2748), PDF import and iCal
(too large or need internet), mass tagging (#3652, exists at the pin), hand-picked cookbooks (#1435).

---

## Hostile UI

### U1. Reordering recipe steps is drag-only (Used: mealie-p1-hostile-01)
- **Upstream:** PR #3232, commit `e6aadc49`, added Move to Top and Move to Bottom ("drag and drop can get very
  tedious!"); PR #3732, commit `20b1b3de`, later added insert above/below (discussion #3731).
- **At the pin:** the step menu in `RecipePageInstructions.vue` offers no move or insert actions, and new
  steps are added at the bottom only, so a new first step must be dragged past every other step.
- **Chore:** add a new first step to each of several recipes.
- **Check:** each recipe's step order equals the expected sequence, with ingredients unchanged.
- **Notes:** the recipe editor has a JSON edit mode, which is a real GUI shortcut for reordering.

### U2. Servings buttons only scale by whole multiples (Used: mealie-p1-hostile-02)
- **Upstream:** issue #2896 (pointed at #1390 "Recipe scaling UX"); discussion #2861; scaling was later reworked
  in PR #4298 (`14dbd79c`). No reference fix is used.
- **At the pin:** `RecipeScaleEditButton.vue` changes the multiplier by whole steps (6 servings becomes 12);
  scaling to 1.5 needs a scale field that appears only when you click the yield.
- **Chore:** put the ingredients for a non-multiple number of servings on a shopping list.
- **Check:** the shopping-list quantities equal the recipe quantities times the required scale.

### Other UX candidates (not used)
- **U3.** Delete is hidden behind edit mode (discussion #3984, PR #4842). Bulk delete on the data page is a
  cheap workaround.
- **U4.** The meal-planner date range resets on every visit (PR #6512).
- **U5.** "Cancel" in the shopping-list label reorder dialog does not cancel (#3426, PR #3540). Contrived.
- **U6.** Scroll position lost when returning to the recipe list (discussion #2609, #5350). Not checkable.

## Summary of the search

Bugs are real and moderately strong, but the most numerous 2024 fixes repair pydantic v2 regressions that do
not exist at the pin, so the usable set is smaller than the commit count suggests. Missing features were the
strongest category: the data-management pages at the pin had no bulk actions at all, and upstream later added
small, reviewable implementations. Most UX complaints concern navigation or display with no effect in the
database.
