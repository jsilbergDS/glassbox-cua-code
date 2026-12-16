# Task sources: Leantime

How candidate problems for the Leantime tasks were found on GitHub before the tasks were built. Each
candidate is a real upstream issue or fix. Candidates marked **Used** became a published task; the
task's spec in `tasks/<id>/task.yaml` is the authority on what the agent is actually asked to do,
which can differ from the chore sketched here.

- **Repo:** Leantime/leantime
- **Pin:** `73286318a52ea039c00bc7b843ff0d73ea22c594` (`v3.9.7-11`, effectively 3.9.8 code). All six
  published tasks run at this pin.
- **SWEeper-Bench bug (excluded):** the pin commit itself, "keep closed-project To-Dos browsable when the
  project is opened" (#3626/#3627). Nothing below touches it.
- **Screened:** 226 non-merge commits after the pin (all titles; about 25 multi-fix "bug sweep" commit
  bodies read in full, covering about 70 issue numbers), the 135 issues closed after the pin, and about 150
  more issue hits from keyword searches. About 60 candidates were checked against the pinned tree.
- **Verification:** for every "fixed after the pin" candidate, `git merge-base --is-ancestor <fix> 73286318a5`
  reported that the fix is not an ancestor of the pin, and the buggy code was then found in the pinned tree.
- **Search queries** (`gh api search/issues`, `repo:Leantime/leantime is:issue`, sorted by reactions):
  `bulk`, `multiple tasks`, `duplicate project`, `copy`, `import csv`, `move tasks`, `select multiple`,
  `mass edit`, `template`, `recurring`, `label:enhancement`, `clicks`, `UX`, `confusing`, `modal`,
  `pagination`, `annoying`, `hidden`, `sort`, `reorder`, `archive`, `keyboard`, `every time`, `remember`,
  `have to`, `inline edit`, `table view`, `kanban`, `drag`, plus all issues closed after the pin.

Most post-pin fixes are bundled into large "bug sweep" pull requests (#3802, #3805, #3827, #3828, #3835,
#3836, #3746), so a reference fix for one task is the hunks of that single fix, not the whole commit.

## Published tasks

| Task | Post category | Candidate | Upstream |
|---|---|---|---|
| leantime-p1-bug-01 | Bug | B1 | #3685, fix 9a9f49f10 |
| leantime-p1-bug-02 | Bug | B3 | #3633 / #3751, fix 08ef14ec4 |
| leantime-p1-afford-01 | Missing feature | F2 | #2791, #1650 (open) |
| leantime-p1-afford-02 | Missing feature | F3 | #1778 (open) |
| leantime-p1-hostile-01 | Hostile UI | U1 | #3732, improved in 53c556b20 |
| leantime-p1-hostile-02 | Hostile UI | U3 | #3798, improved in fa6de7b91 |

---

## Bugs

### B1. Renaming an Ideas Kanban column breaks the Ideas board for good (Used: leantime-p1-bug-01)
- **Upstream:** issue #3685 (duplicate #3765); fix 9a9f49f10 (PR #3746), not an ancestor of the pin.
- **At the pin:** `app/Domain/Setting/Controllers/EditBoxLabel.php:52` casts the idea status key
  (`'validation'`, `'idea'`, ...) to an integer, so `Setting::saveProjectLabel` stores the label under key 0,
  and every later render of the board fails with "Undefined array key 0" (HTTP 500). The column is never
  renamed, and there is no way to undo it in the UI.
- **Chore:** rename an Ideas column ("In Review" to "Pilot").
- **Check:** the stored label array (`zp_settings`, `projectsettings.<pid>.idealabels`) has the new name under
  the right key and no integer key 0.
- **Notes:** a loud failure. The fix is a small cast in the controller, and the agent also has to repair the
  bad setting it already stored.

### B2. Deleting a Blueprint board or sticky silently does nothing (not used)
- #3696, fix 7a7ff5bbd. The delete template reads `$_GET['id']` while the id arrives as a path segment, so the
  delete is skipped and the page still reports success. Not used: an agent got around the bug by typing the
  delete URL with `?id=` in the address bar, which works only because of the bug itself.

### B3. The goal dialog has no "Current Value" input (Used: leantime-p1-bug-02)
- **Upstream:** issues #3633 and #3751; fix 08ef14ec4 (PR #3634), not an ancestor of the pin.
- **At the pin:** `app/Domain/Goalcanvas/Templates/canvasDialog.blade.php:60-63` puts an `@if (...) readonly
  ... @endif` inside an `<x-global::forms.text-input>` component tag. Blade does not compile that, so the
  input is never rendered, and `EditCanvasItem.php` saves `currentValue` as empty when the field is missing.
- **Chore:** update a goal's current value (to 1250).
- **Check:** the goal's `currentValue` in `zp_canvas_items`.
- **Notes:** no workaround in the GUI. The fix is a one-line Blade change.

### Other bug candidates (not used)
- **B4.** Hidden dashboard widgets can't be restored once the Welcome widget drops out of the saved grid
  (#3791, fix 7a1c05d76). Needs a seeded bad grid and a cache reset.
- **B5.** Two files uploaded to a To-Do in the same second overwrite each other (#3783, fix 7a1c05d76).
  Needs local files for the browser's file picker; uploading one at a time avoids it.
- **B6.** Uploads fail with HTTP 500 for some non-ASCII file names (#3782, #3153; fix 7a1c05d76). Same
  file-picker dependency.
- **B7.** Subtasks added from a To-Do don't land in the parent's sprint (#2078, fix 2c7184438). Easy
  workaround.
- **B8.** The table view shows due dates one day late for users west of UTC (#3787, fix e4976befe).
  Display only; other views show the right date.

Also screened and rejected: issues whose effect is read-only, display-only, API-only or security-related,
issues already fixed at the pin, and issues with trivial workarounds (#3756, #3789, #3738, #3611, #3624,
#3625, #3819, #3743, #1413, #3099, #415, #3139/#3733, #3630, #3640, #3201, #3636, #3632, #3692, #3754, #3755,
#3808-3813).

---

## Missing features

### F2. Duplicate a To-Do (Used: leantime-p1-afford-01)
- **Upstream:** issues #2791 and #1650 ("Duplicate To-Dos"), both still open; never implemented upstream.
- **At the pin:** the To-Do menu (`Tickets/Templates/partials/ticketsubmenu.blade.php`) has only Edit, Move,
  Add Subtask and Delete. There is no copy or duplicate function for To-Dos (only `Projects::duplicateProject`).
- **Chore:** make copies of several To-Dos with the same description, tags, milestone and assignee.
- **Check:** the new rows in `zp_tickets` carry the source's fields, with status New.
- **Notes:** no upstream implementation, so the reference feature in this repo is ours.

### F3. Bulk edit To-Dos: tags and due dates (Used: leantime-p1-afford-02)
- **Upstream:** issue #1778 (open; comments ask for bulk tagging and moving to the next sprint). A
  `bulkEditTasks` API exists but is not reachable from the GUI.
- **At the pin:** the table view (`showAll.blade.php`) has per-row dropdowns for status, milestone, effort,
  priority, user, sprint and due date, but no multi-select, and tags are editable only in each To-Do's dialog.
- **Chore:** add a tag to every open To-Do in a milestone and move their due dates one week later.
- **Check:** exactly those To-Dos have the tag (other tags kept) and the due date shifted by seven days;
  decoys are untouched.
- **Notes:** long but doable by hand. No upstream GUI reference, so the reference feature is ours.

### Other feature candidates (not used)
- **F1.** Add or remove rows and columns in a document table (#3345, implemented in c7b8330be). Not used: the
  change is JavaScript-only, and Leantime's front end ships prebuilt in the image, so front-end edits never
  take effect after a restart.
- **F4.** Sort Kanban cards within a column (#1536, implemented in 47f96d850). Drag-heavy.
- **F5.** Edit tags inline in the To-Do table (#3148, open). Overlaps F3.
- **F6.** Link one goal to several milestones (#2939, implemented in b9604a4fb). Needs a schema change.
- **F7.** Multiple dependencies for a milestone (#268, open). Impossible rather than slow; needs a schema
  change.

Also rejected because the capability exists at the pin or the effect isn't checkable: CSV import (#767), move a
To-Do between projects (#180/#768), and #3236, #2004, #786, #1798, #349, #3731, #1322/#1509, and global search.

---

## Hostile UI

### U1. Attachment names cut to 10 characters, with no tooltip (Used: leantime-p1-hostile-01)
- **Upstream:** issue #3732; improved in 53c556b20 (PR #3734), which shows the full name. Not an ancestor of
  the pin.
- **At the pin:** `{{ substr($file['realName'], 0, 10) . '(...).' . $file['extension'] }}` in three
  templates, so similar file names all render the same (for example `Contract_d(...).pdf`).
- **Chore:** delete one outdated attachment and keep its look-alikes.
- **Check:** only that attachment's `zp_file` row is gone.
- **Notes:** slow rather than blocked: the agent can tell files apart by downloading or inspecting them.

### U3. Kanban column headers don't scroll with the columns on wide boards (Used: leantime-p1-hostile-02)
- **Upstream:** issues #3798 (open) and #3394; improved in fa6de7b91 (PR #3800), which syncs header scrolling.
  Not an ancestor of the pin.
- **At the pin:** no header scroll sync in `showKanban.blade.php`. After a horizontal scroll on a board with
  many statuses, the visible headers no longer match the columns, so a dropped card can land in the wrong
  status.
- **Chore:** move several cards to named statuses on a wide board.
- **Check:** each card's `status` is the requested one; other cards unchanged.
- **Notes:** the card dialog's status select is a full alternative to dragging. The reference fix adapts
  upstream's CSS into the template because the front-end bundle is prebuilt.

### Other UX candidates (not used)
- **U2.** Tags are edited one To-Do at a time through the full dialog (#3148, #1778, #2538). Same need as F3.
- **U4.** Kanban column counts shown only on hover (f9c738cbb). Read-only.
- **U5.** Priority sorts by label text in the table (#1715, #3753; fixed in 7a1c05d76). Careful agents read
  the labels.
- **U6.** The Ideas Kanban "Edit board" menu item does nothing (#3743, fixed in 368cdc9e4). Works from the Wall
  view.

Also rejected: #3610 (fixed before the pin), #3277, #3737, #2064, #1117, and mobile-only items (#3350, #1357,
#3276).

## Summary of the search

Bugs were the richest category for Leantime: upstream ran large, well-documented bug sweeps after the pin,
so many real, GUI-reachable bugs are naturally present at the pin, each with a precise fix commit. Real demand
for missing features is thinner (the top open requests have 3 to 9 reactions), and the two used here have no
upstream implementation. Most UX complaints concern display, so only the two whose friction can produce a
wrong write were used.
