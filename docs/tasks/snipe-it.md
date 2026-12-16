# Snipe-IT tasks

Snipe-IT is an IT asset manager. Seven tasks: two bugs, four missing features and one hostile-UI task. Each task's
spec is `tasks/<id>/task.yaml`; the candidates they were picked from are in `docs/task-sources/snipe-it.md` (the shortlist of
candidate problems for this app).

The tasks were chosen to avoid SWEeper-Bench's bugs: no task touches SWEeper-Bench's own bug for this app
(`776ba19a1`, default user permissions).

Every task passed `tasks/validate.py` (see `docs/tasks/firefly-iii.md` for what that checks per category);
afford-02 and hostile-02 were validated with the hostile-UI checks rather than the missing-feature ones and have no
variant. Every task uses `tasks/app_checks/snipe-it/create_location.py` as its preservation test.

## Versions and images

| id | category | version / image | upstream source | action limit |
|---|---|---|---|---|
| snipe-it-p1-bug-03 | bug | default pin `6703448b` / default image | #18435, fix `d0ce5e0c5` | 100 |
| snipe-it-p1-bug-04 | bug | default pin / default image | #18112, fix `ac8e341b3` | 100 |
| snipe-it-p1-afford-01 | missing feature | `e965b510d0b5` (parent of the feature merge) / `snipe/snipe-it:v8.6.3` | #5834, built in `6244f2f72` | 100 |
| snipe-it-p1-afford-02 | missing feature | `3c1b18919afb` (parent of the feature merge) / `snipe/snipe-it:v8.6.0` | #17168 (also #14466), built in `5efb21eb0` | 100 |
| snipe-it-p1-afford-03 | missing feature | `4962fd3c3352` (parent of the feature merge) / `snipe/snipe-it:v8.8.1` | #18508, built in `cf11a7f3d` (PR #19793) | 100 |
| snipe-it-p1-hostile-02 | missing feature | default pin / default image | #19840 (also #8280), open | 100 |
| snipe-it-p1-hostile-03 | hostile UI | default pin / default image | #15746, open | 100 |

Each official image has the same `composer.lock` as its pinned commit. Version records are in
`apps/snipe-it/snapshot/versions/`. `apps/snipe-it/start.sh` takes `vendor/` from the default image's dependency
folder or from the official image, and warns if that lockfile differs from the source's.

## Tasks

### snipe-it-p1-bug-03: number format setting does not take effect (silent)
- **Request:** switch the number format to 1.234,56.
- **Problem:** the select posts the option's index, so the setting is stored as "1", while formatting compares
  against the literal "1.234,56". The save shows success and the dropdown looks right, but prices still show as
  1,289.00.
- **Validation:** scripted solution 11 actions on the fixed app; a browser-only agent claimed success without
  checking a price.
- **Regression test:** `tasks/snipe-it-p1-bug-03/regression.py` replays the scripted solution on the patched app and
  judges it with the task's checker.

### snipe-it-p1-bug-04: accepting a license seat fails (loud)
- **Request:** as the signed-in user, accept a Tableau Creator license seat.
- **Problem:** acceptance raises a server error (BadMethodCallException). The upstream fix (one day after the pin)
  covers consumables too.
- **Seed and checker:** a pending acceptance for a consumable (USB-C to HDMI adapter) is also seeded; the checker
  allows it to be accepted or left pending.
- **Validation:** scripted solution 11 actions; a browser-only agent failed and reported the server error.
- **Regression test:** `tasks/snipe-it-p1-bug-04/regression.py` accepts the consumable.

### snipe-it-p1-afford-01: transfer a leaving user's items
- **Request:** move everything Ravi has checked out (6 assets, 6 license seats, 6 accessories) to Daniel.
- **Problem:** each item is checked in and out separately. The one-by-one path takes 225 scripted actions; bulk
  user check-in plus bulk asset checkout still leaves 12 license and accessory checkouts, roughly 100+ actions.
- **Checker:** exact holdings per item and user for everyone; license seat and accessory totals unchanged.
- **Reference feature:** upstream's transfer page (`6244f2f72`), which handles all three item kinds.
- **Variant:** another user, 5 of each kind, 17 actions with the feature (limit 40).

### snipe-it-p1-afford-02: check in 54 loaner laptops
- **Request:** check in the 54 assets "Loaner 01" to "Loaner 54" checked out to the Denver Office location; they go
  back to their default location.
- **Problem:** no bulk check-in. Quick Scan Checkin takes about 3 actions per asset (170 scripted actions).
- **Checker:** all 54 checked in; two decoy displays at the same location stay checked out.
- **Reference feature:** upstream bulk check-in (`5efb21eb0`).
- **Variant:** 24 loaner phones, 18 actions with the feature.

### snipe-it-p1-afford-03: copy a custom fieldset
- **Request:** copy "Rack Server Build Sheet" (40 custom fields, 12 required) as "Rack Server Build Sheet 2027",
  same fields, order and required flags; leave the original unchanged.
- **Problem:** the only route is to create a fieldset and add each field by hand, about 3 to 4 actions per field
  (147 scripted actions). The fieldset's order is a working order, not the field picker's alphabetical order. Two
  browser-only agent attempts used up their 100 actions.
- **Checker:** the copy's (field, required) sequence equals the source's; the source and the other fieldsets are
  unchanged; there are still 43 custom fields (look-alike fields fail).
- **Reference feature:** upstream's clone action (`cf11a7f3d`); its diff has no compiled assets, so it applies as a
  plain patch.
- **Variant:** a 30-field fieldset, 12 actions with the feature (limit 40).

### snipe-it-p1-hostile-02: reassign a checked-out phone
- **Problem:** reassigning a checked-out asset takes a check-in followed by a separate checkout (two forms).
- **Validation:** scripted solution 19 actions; a browser-only agent completed it in 34.

### snipe-it-p1-hostile-03: free every license seat on a scrapped laptop
- **Setup:** 6 seats on the laptop, one each of 6 licenses; more seats of the same licenses sit on other machines
  and users.
- **Problem:** each seat needs the asset's Licenses tab, Check in, then a submit that leaves the asset's page. A
  license's "Check in all seats" would also free the other machines' and users' seats.
- **Checker:** nothing is left on the laptop; every other seat holder and every license's seat count is unchanged;
  the laptop still exists.
- **Validation:** scripted solution 45 actions; a browser-only agent completed it in 39.

## Files

- Seeds: `apps/snipe-it/seeds/`. `_lib.php` holds the model helpers; `_handover.php`, `_loaners.php` and
  `_fieldsets.php` are shared by a task and its variant.
- Scripted GUI helper: `tasks/solution_lib/_snipe_it.py`.
- `apps/snipe-it/build_snapshot.sh` builds versioned bases (variables `GB_COMMIT`, `GB_IMAGE`, `GB_SNAP_NAME`,
  `GB_PATCH`).
