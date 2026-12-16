# Firefly III tasks

Firefly III is a personal finance manager. Seven tasks: two bugs, three missing features and two hostile-UI
tasks. Each task's spec is `tasks/<id>/task.yaml`; the candidates they were picked from are in
`docs/task-sources/firefly-iii.md` (the shortlist of candidate problems for this app, with ids such as B1, F3, U2).

Every task passed `tasks/validate.py`. For bugs that means: the scripted solution passes on a fixed copy of the
app and fails on the original, the reference fix is enough, the failure is visible in the GUI, and a browser-only
agent attempt does not complete the task. For missing features: the one-by-one GUI path is well over the action
limit, and a variant of the task fits the limit once the reference feature is in place. For hostile UI: the task
can be done by hand.

## Versions and images

| release | commit | image | tasks | why this version |
|---|---|---|---|---|
| 5.6.16 | ef8f9672af4e | fireflyiii/core:version-5.6.16 | bug-01 | last release before the upstream fix 55a6cc5cd (5.7.0) |
| 5.7.9 | 986863f1d266 | fireflyiii/core:version-5.7.9 | bug-02 | last release before the upstream fix 29dce924c (5.7.10) |
| 5.6.9 | 9795f46bea90 | fireflyiii/core:version-5.6.9 | hostile-01 | last release before the upstream change 235639b72 (5.6.10) |
| default pin | 048db14a08f8 | the app's default image | afford-01, afford-02, afford-03, hostile-02 | the problem is present and upstream has no fix that fits |

Each official image's `composer.lock` matches its tag. Version records are in `apps/firefly-iii/snapshot/versions/`.

## Tasks

| id | category | request (short) | action limit | upstream source |
|---|---|---|---|---|
| firefly-iii-p1-bug-01 | bug | add the British pound as a currency | 100 | #5852, fix 55a6cc5cd |
| firefly-iii-p1-bug-02 | bug | create a revenue account with a given account number | 100 | #6165, fix 29dce924c |
| firefly-iii-p1-afford-01 | missing feature | set each month's "available to budget" for 2025 to the budgeted total | 40 | #4198 |
| firefly-iii-p1-afford-02 | missing feature | copy 12 tagged trip transactions into December | 40 | discussion #5766 |
| firefly-iii-p1-afford-03 | missing feature | merge 10 withdrawal/deposit pairs into transfers | 40 | #5675 |
| firefly-iii-p1-hostile-01 | hostile UI | apply a rule to January-March transactions only | 100 | commit 235639b72 |
| firefly-iii-p1-hostile-02 | hostile UI | sort the asset accounts alphabetically | 150 | #7699 (cited in the post; the spec records #5737) |

### firefly-iii-p1-bug-01: re-add a deleted currency
- **Problem:** the uniqueness check counts deleted currencies, so re-creating a removed currency fails with "The
  code has already been taken", and GBP is not listed.
- **Checker:** GBP exists with symbol £ and 2 decimal places, and is enabled.
- **Reference fix:** the upstream diff (`tasks/firefly-iii-p1-bug-01/reference_fix.diff`).
- **Regression test:** `tasks/firefly-iii-p1-bug-01/regression.py` re-adds Bitcoin as BTC with the deleted
  currency's name and symbol. It fails on the original app and passes with the fix.

### firefly-iii-p1-bug-02: an expense and a revenue account share an account number
- **Problem:** an account number used by any other account blocks saving ("already in use").
- **Reference fix:** the upstream diff.
- **Regression test:** `tasks/firefly-iii-p1-bug-02/regression.py`: an expense account with a revenue account's
  number must save, and a second asset account with an existing asset's number must still be refused.
- **Seed note:** at 5.7.9 the account-create pages open an intro tour whose overlay swallows clicks; the seed marks
  those tours as seen.

### firefly-iii-p1-afford-01: "available to budget" for every month of 2025
- **Problem:** the amount is typed by hand, one month at a time. The one-by-one path took 89 scripted actions.
- **Reference feature (ours):** a form that sets "available to budget" to the budgeted total for every period in a
  date range. Upstream later computed the amount automatically (c25b63d87, recorded as `upstream_fix` for
  comparison), but that change only acts when a budget limit changes and removes the manual form, so it cannot do
  this job on existing limits.
- **Variant:** the same job for 2024, 14 actions with the feature (limit 30).

### firefly-iii-p1-afford-02: copy a trip's transactions into December
- **Problem:** a clone is always dated today, one transaction at a time. Cloning each and then fixing the dates
  with one mass edit took 107 scripted actions.
- **Reference feature (ours):** "Clone selected" in the transaction list's mass-action menu, which then opens mass
  edit on the copies.
- **Variant:** another tag copied into November, 32 actions with the feature (limit 40).

### firefly-iii-p1-afford-03: merge withdrawal/deposit pairs into transfers
- **Problem:** there is no merge; each withdrawal is converted to a transfer and each deposit deleted. That path
  took 75 scripted actions. A route through rules exists but also exceeds the limit.
- **Reference feature (ours; upstream never built #5675):** "Merge into transfers" in the mass-action menu
  (`MassController::mergeIntoTransfers`). For each selected withdrawal or deposit it finds the other half (opposite
  type, same day, amount and currency, between two different asset accounts), turns the withdrawal into a transfer
  and deletes the deposit. Unmatched rows are left alone, with a warning.
- **Variant:** 8 standing orders into a holiday fund, with 2 interest deposits that must stay; 18 actions with the
  feature (limit 30).
- **Scripts:** `tasks/firefly-iii-p1-afford-03/solution.py` (ordinary path) and
  `tasks/firefly-iii-p1-afford-03/solution_rules.py` (rule path, not run automatically).

### firefly-iii-p1-hostile-01: apply a rule to a date range
- **Problem:** "Apply rule to existing transactions" shows a native browser confirm dialog with a long warning;
  dismissing it silently does nothing. Upstream later removed the dialog (235639b72).
- **Validation:** scripted solution 17 actions; a browser-only agent completed it in 27.

### firefly-iii-p1-hostile-02: sort asset accounts by name
- **Problem:** dragging is the only way to order accounts, and drags on the second page scramble the order. The
  scripted solution raises the page size to 50 and then drags (30 actions).
- **Validation:** a browser-only agent completed it in 123 of 150 actions.

## Files

- Seeds: `apps/firefly-iii/seeds/firefly-iii-p1-*.php`, with helpers `_p1_available.php` and `_p1_trip.php`.
- Each task's folder, `tasks/firefly-iii-p1-*/`: spec (`task.yaml`), checker, scripted solution and reference
  change (`reference_fix.diff`: upstream's fix for the bug and hostile-UI tasks, ours for the missing features).
  Shared GUI helpers: `tasks/solution_lib/_firefly_p1.py`.
- Regression tests: `tasks/firefly-iii-p1-bug-0{1,2}/regression.py`.
- Task database dumps: `apps/firefly-iii/snapshot/tasks/`.
