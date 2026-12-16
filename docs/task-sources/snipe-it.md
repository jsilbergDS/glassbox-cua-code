# Task sources: Snipe-IT

How candidate problems for the Snipe-IT tasks were found on GitHub before the tasks were built. Each
candidate is a real upstream issue or fix. Candidates marked **Used** became a published task; the task's spec
in `tasks/<id>/task.yaml` is the authority on what the agent is actually asked to do, which can differ from
the chore sketched here.

- **Repo:** grokability/snipe-it.
- **Mining pin:** `6703448b80c2fd6acdc83fe398b81d4372b9784c` (`v8.3.3-208`, v8.3.4 develop). The evidence below
  ("at the pin") was checked at this commit. Tasks built from a feature that upstream later added run on the
  parent of that feature's merge (see the table).
- **SWEeper-Bench exclusion:** `git log 32a2eed5..6703448b` is `776ba19a1` "Define default permissions array"
  (`app/Models/User.php`, RB-20434). Nothing below touches it or the same issue.
- **Screened:** about 600 titles: the pull requests merged into develop in the six months after the pin, the
  issues closed in the eight months after it, about 4,370 non-merge develop commits after the pin
  (keyword-filtered to about 400 "fix" titles), and about 25 issue searches. About 75 were checked in detail,
  including a scripted check that the lines each fix removes are present at the pin. Many post-pin fixes
  repair regressions introduced after the pin (for example #18325, #18308, #19643); those are not at the pin
  and were dropped.
- **Queries:** `gh pr list --search "merged:<range> base:develop"`; `gh issue list --search "is:issue
  closed:<range> reason:completed"`; issue searches sorted by reactions: `bulk in:title`, `bulk checkout
  in:title`, `bulk checkin in:title`, `clone in:title`, `license multiple users`, `accessories bulk`,
  `consumables bulk`, `license bulk`, `bulk delete`, `bulk edit locations`, `bulk edit consumables`,
  `bulk edit groups users`, `"not saved"`, `not saving`, `wiped`, `cleared after`, `removed when`,
  `does not save`, `overwrites`, `resets`, `blank after`, `lost after edit`, `clicks`, `per page`,
  `redirect after`, `remember column`, `confirmation`, `annoying`, `tedious`, `hidden`, `UX`; plus
  `git log 6703448b..origin/develop --no-merges | grep -iE 'fix|bug'`.
- **Verification:** "not an ancestor" means `git merge-base --is-ancestor <fix> 6703448b` returned 1.

## Published tasks

| Task | Post category | Candidate | Upstream | Version used |
|---|---|---|---|---|
| snipe-it-p1-bug-03 | Bug | B3 | #18435, fix `d0ce5e0c5` | mining pin |
| snipe-it-p1-bug-04 | Bug | B6 | #18112, fix `ac8e341b3` | mining pin |
| snipe-it-p1-afford-01 | Missing feature | F1 | #5834, implemented in `6244f2f72` | parent of `6244f2f72` |
| snipe-it-p1-afford-03 | Missing feature | F2 | #18508, implemented in `cf11a7f3d` | parent of `cf11a7f3d` |
| snipe-it-p1-afford-02 | Missing feature | F3 | #17168, #14466, implemented in `5efb21eb0` | parent of `5efb21eb0` |
| snipe-it-p1-hostile-02 | Missing feature | U2 | #19840, #8280 | mining pin |
| snipe-it-p1-hostile-03 | Hostile UI | U3 | #15746 (open) | mining pin |

The id of snipe-it-p1-hostile-02 says `hostile`, but it is a missing-feature task: ids were fixed before the
final grouping.

---

## Bugs

### B3. The number-format setting cannot be saved as `1.234,56` (Used: snipe-it-p1-bug-03)
- **Upstream:** issue #18435 (confirmed, reproducible on the demo); fix PR #18578, merge `d0ce5e0c5`. Not an
  ancestor of the pin; the line the fix removes is present at the pin. The problem was introduced before the
  pin, in `b2e9eb866`.
- **At the pin:** `settings/localization.blade.php` passes the two formats as a plain list to a select that
  renders each option's index as its value. The setting is stored as `"0"` or `"1"`, while the code that
  formats numbers compares against the literal `'1.234,56'`. The page reports success, and prices still show
  as 1,000.00.
- **Chore:** switch the way numbers are shown to the 1.234,56 format.
- **Check:** `settings.digit_separator = '1.234,56'`.
- **Notes:** a one-line fix.

### B6. Licenses and consumables cannot be accepted or declined (Used: snipe-it-p1-bug-04)
- **Upstream:** issue #18112; fix PR #18115, merge `ac8e341b3` (merged one day after the pin). Not an ancestor
  of the pin; all lines the fix removes are present at the pin.
- **At the pin:** `Account/AcceptanceController.php` calls `$item->checkouts()`, which exists only on assets
  and accessories, so accepting a license seat or consumable fails with a server error page.
- **Chore:** as the end user, accept a license assigned to you.
- **Check:** the acceptance row for that seat is marked accepted and not declined.
- **Notes:** not SWEeper-Bench's bug: SWEeper's is `776ba19a1` (RB-20434); this is a different code path
  (RB-20449).

### Other bug candidates (not used)
- **B1.** A category with a EULA cannot stop check-in emails, and editing it silently re-enables them (#17738,
  fix `dfc6cdc12`).
- **B2.** A child asset is left behind when its parent is checked in (#18905, fix `c22e4c00a`). Has a GUI
  workaround.
- **B4.** A custom checkbox field cannot be cleared (#17312). Fixed before the pin; would need a revert.
- **B5.** An expected check-in date typed into the first of two duplicate fields is dropped (#17240). Fixed
  before the pin; noisy.
- **B7.** Scanner bulk audit sets the next audit date to today when no interval is configured (#18495).
  Depends on an unstated convention.
- **B8.** Changing an idle asset's default location leaves its current location stale (#17332, open).
  Maintainers call it a feature request.

Also dropped (not at the pin or not reachable from the GUI): #18325, #18308, #19643, #18024, #18160,
#18248/#18256, #16990, #17662.

---

## Missing features

### F1. Transfer all of a departing user's items to another user (Used: snipe-it-p1-afford-01)
- **Upstream:** request #5834 (52 comments; duplicates #8280, #15795, #19840). Implemented in PR #19350, merge
  `6244f2f72` (new `UserItemTransferController`).
- **Before the feature:** each asset, license and accessory is checked in and checked out separately.
- **Chore:** move everything one user has checked out (hardware, licenses, accessories) to another user.
- **Check:** nothing remains assigned to the first user, and each item is assigned to the second.

### F2. Clone a custom fieldset (Used: snipe-it-p1-afford-03)
- **Upstream:** request #18508. Implemented in PR #19793, merge `cf11a7f3d` (`app/Livewire/CloneFieldset.php`).
- **Before the feature:** a copy is built by creating a fieldset and adding each field one at a time (field,
  order, required).
- **Chore:** copy a fieldset under a new name with the same fields, order and required flags, leaving the
  original unchanged.
- **Check:** the new fieldset's field rows equal the source's (field ids, order, required).

### F3. Bulk check-in of selected assets (Used: snipe-it-p1-afford-02)
- **Upstream:** requests #17168, #14466, #19214. Implemented in PR #19056, merge `5efb21eb0`; a location
  option followed in PR #19216.
- **Before the feature:** the asset list's bulk actions offer no check-in. Each asset has its own check-in
  form, or the separate Quick Scan Checkin page takes one asset tag at a time.
- **Chore:** check in a large batch of returned loaner laptops.
- **Check:** the assets are checked in, with check-in log rows.
- **Notes:** Quick Scan Checkin is a workaround that an agent can find within the action limit.

### Other feature candidates (not used)
- **F4.** Bulk edit locations (#9163, #17455, #19003; implemented in `b0032fbbf`).
- **F5.** Bulk edit accessories, consumables and components (#12314, #15195; implemented in several PRs).
- **F6.** Check out one license or accessory to several users at once (#15243, #7351; not implemented
  upstream).
- **F7.** Bulk audit of selected assets (#17168, #4644; implemented in `f467e2307`). The scanner page is a
  near-equivalent workaround.

---

## Hostile UI

### U2. Reassigning a deployed asset takes a check-in and then a check-out (Used: snipe-it-p1-hostile-02)
- **Upstream:** complaints #19840 (folded into the transfer work), #8280, #15795. The user-level transfer in
  `6244f2f72` (F1) is the related upstream improvement.
- **At the pin:** a deployed asset's edit form has no assignee field, and the Checkout button is hidden until
  the asset is checked in.
- **Chore:** give one user's phone to another user.
- **Check:** the asset is assigned to the new user.

### U3. Checking in every license seat on an asset (Used: snipe-it-p1-hostile-03)
- **Upstream:** complaint #15746 (open): no "check in all" for the license seats on an asset, and after each
  check-in the redirect goes to the license or user page, not back to the asset.
- **At the pin:** `licenses/checkin.blade.php` offers only index, item or user redirect targets.
- **Chore:** free every license seat assigned to an asset that will be scrapped, leaving everything else as is.
- **Check:** no license seat remains assigned to that asset.

### Other UX candidates (not used)
- **U1.** Accepting several assigned items one at a time, each with a drawn signature (#18327, #5947). Not
  used: it involves legal agreements and signatures.
- **U4.** Wide tables push the scrollbar and action columns off-screen (#18467, #17355). Hard to score.
- **U5.** "Return to previous page" after editing an accessory goes to the dashboard (#18138). Minor.
- **U6.** Users bulk edit with Groups replaces existing group memberships. No upstream complaint found.

## Summary of the search

Missing features were the strongest category: upstream shipped a wave of long-requested bulk and transfer
features after the pin, each absent at the pin with a clean reference implementation. Bugs present at the pin
are small (one-line or form-state issues), and many later fixes repair regressions that are absent at the pin.
UX complaints are real but upstream mostly answered them with features.
