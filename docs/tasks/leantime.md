# Leantime tasks

Leantime is a project-management app (To-Dos, milestones, goals, Kanban and idea boards). Six tasks: two bugs, two
missing features and two hostile-UI tasks. Each task's spec is `tasks/<id>/task.yaml`; the candidates they were
picked from are in `docs/task-sources/leantime.md` (the shortlist of candidate problems for this app).

## Version and image

Every task uses the same version and image:
- Pin: `73286318a52ea039c00bc7b843ff0d73ea22c594`.
- Image: the app's default image (`ghcr.io/evigbyen/sweeper-097:alpha`).

Every problem below is present at the pin: each upstream fix was checked not to be an ancestor of the pin, and the
problem itself was confirmed on the running app.

Leantime's JavaScript and CSS bundle is prebuilt in the image (`apps/leantime/start.sh` copies it from
`/opt/product-deps/frontend-dist`), and the restart tool does not rebuild it. Changes to PHP and Blade templates take
effect on restart; changes to the JavaScript or CSS sources do not.

Seeds run as PHP, with shared helpers in `apps/leantime/seeds/_lib.php`, `_p1_dup.php` and `_p1_bulk.php`.
Scripted GUI helpers are in `tasks/solution_lib/_leantime.py`.

## Tasks

| id | category | request (short) | action limit | upstream source |
|---|---|---|---|---|
| leantime-p1-bug-01 | bug | rename the Ideas board column "In Review" to "Pilot" | 100 | #3685, fix 9a9f49f10 (the #3685 hunks only) |
| leantime-p1-bug-02 | bug | set a goal's current value to 1250 | 100 | #3633 / #3751, fix 08ef14ec4 |
| leantime-p1-afford-01 | missing feature | make "QA:" and "Docs:" copies of 4 To-Dos | 60 | #2791, #1650 (open) |
| leantime-p1-afford-02 | missing feature | tag every open Billing To-Do and move its due date a week later | 80 | #1778 (open) |
| leantime-p1-hostile-01 | hostile UI | delete one of three attachments whose names are all cut to "Contract_d(...).pdf" | 100 | #3732, improved in 53c556b20 |
| leantime-p1-hostile-02 | hostile UI | move 5 cards on a wide Kanban board | 150 | #3798, fixed in fa6de7b91 |

### leantime-p1-bug-01: rename an Ideas Kanban column
- **Problem:** the rename is stored under key 0, and the Ideas board then returns HTTP 500 on every load.
- **Validation:** scripted solution 14 actions on the fixed app; a browser-only agent failed and reported the
  errors.
- **Regression test:** `tasks/leantime-p1-bug-01/regression.py` renames a second idea column and a To-Do status
  label.

### leantime-p1-bug-02: set a goal's current value
- **Problem:** the goal dialog shows a "Current Value" label but no input (an `@if` inside the Blade component tag
  does not compile). Saving the dialog also blanks the stored value.
- **Validation:** scripted solution 14 actions; a browser-only agent failed and reported the missing input.
- **Regression test:** `tasks/leantime-p1-bug-02/regression.py` checks that a title-only save keeps the current
  value.

### leantime-p1-afford-01: duplicate To-Dos
- **Job:** 8 new To-Dos ("QA: X" and "Docs: X" for 4 originals), each with the original's description, tags,
  milestone and assignee, status New.
- **Problem:** To-Dos cannot be duplicated. The GUI path takes 150 scripted actions (limit 60).
- **Reference feature (ours, since upstream #2791 is open):** a "Duplicate To-Do" menu item plus a dialog; PHP and
  Blade only.
- **Variant:** "Review: X" copies in another project, 23 actions with the feature (limit 40).

### leantime-p1-afford-02: bulk-edit To-Dos
- **Job:** add the tag "billing-v2" and move the due date 7 days later on the 18 open To-Dos of the Billing
  milestone.
- **Problem:** no bulk edit. The GUI path takes 153 scripted actions (limit 80).
- **Reference feature (ours):** a bulk "add tag / move due date by N days" form on the table view, applying to the
  filtered rows; PHP and Blade only.
- **Variant:** another project and tag, +3 days, 15 actions with the feature (limit 40).

### leantime-p1-hostile-01: delete the outdated contract attachment
- **Problem:** three contract files on one To-Do all render as "Contract_d(...).pdf" with no tooltip. The download
  link's URL carries the real name, so hovering or opening each file tells them apart.
- **Validation:** scripted solution 15 actions; a browser-only agent completed it, using all 100 of its actions.

### leantime-p1-hostile-02: move cards on a wide Kanban board
- **Problem:** after a horizontal scroll the column headers sit over the wrong columns, so a dropped card can land
  in a different status (checked at 1280x800). The card dialog's status menu is a full alternative to dragging.
- **Validation:** a browser-only agent completed it in 49 of 150 actions.
- **Reference fix:** upstream's `showKanban.blade.php` change, plus upstream's `kanban.css` rule moved into an
  inline `<style>`, because the CSS bundle is prebuilt (see above).
