# Paperless-ngx tasks

Paperless-ngx is a document archive. Four tasks, all missing features. Each task's spec is
`tasks/<id>/task.yaml`; the candidates they were picked from are in `docs/task-sources/paperless.md` (the shortlist of candidate problems
for this app).

Every task passed `tasks/validate.py` (see `docs/tasks/firefly-iii.md` for what that checks per category).
hostile-02 and hostile-04 were validated with the hostile-UI checks rather than the missing-feature ones and have no
variant.

## Version and image

All four tasks run v3.3.3 (commit `31caf01ae54d`, the app's default pin) on the official image. The app has
no bulk action for any of the four jobs at that version.

The image ships a prebuilt Angular front end. The restart tool rebuilds it when the agent has changed `src-ui/`
(`apps/paperless/restart.sh` runs `apps/paperless/build-ui.sh` before restarting), so front-end changes take
effect, and build errors are returned to the agent. The reference features below are backend changes used
through Django REST Framework's browsable API pages, which are plain web pages.

## Tasks

| id | category | request (short) | action limit | upstream source |
|---|---|---|---|---|
| paperless-p1-afford-01 | missing feature | set the document date of 40 documents to 31 December 2025 | 100 | discussion #11282 |
| paperless-p1-afford-03 | missing feature | give 60 documents consecutive archive serial numbers in date order | 100 | discussion #10490 |
| paperless-p1-hostile-02 | missing feature | merge 5 duplicate correspondents into 3 | 150 | discussions #2706, #14077 |
| paperless-p1-hostile-04 | missing feature | link 10 documents to each other | 100 | discussion #13896 |

### paperless-p1-afford-01: bulk-set the document date
- **Problem:** there is no bulk way to change the created date (no bulk-edit method, no date control in the bulk
  editor, and workflows cannot set it). Each document is opened, changed and saved, about 7 actions each.
- **Validation:** two browser-only agent attempts did not finish within 100 actions.
- **Reference feature (ours):** a `set_created` bulk-edit method.
- **Variant:** 20 other documents to 30 June 2024, 11 actions with the feature (limit 40).

### paperless-p1-afford-03: archive serial numbers in a row
- **Seed:** 60 delivery notes tagged "Order 4711", added in shuffled order; 10 archived documents already hold
  serial numbers 1991-2000.
- **Checker:** the order's documents hold 2001-2060 in created-date order (then id); the archive keeps its numbers;
  nothing else has a serial number.
- **Problem:** serial numbers are assigned one document at a time (about 3 actions each with the field's "+1"
  button; 188 scripted actions in all). Two browser-only agent attempts did not finish within 100.
- **Reference feature (ours):** an `assign_asn` bulk-edit method.
- **Variant:** "Order 4712", 25 slips continuing after 3150, 11 actions with the feature (limit 40).

### paperless-p1-hostile-02: merge duplicate correspondents
- **Problem:** there is no merge; each duplicate's documents are moved by hand, then the duplicate is deleted.
- **Validation:** a browser-only agent completed it in 67 of 150 actions.

### paperless-p1-hostile-04: link 10 documents to each other
- **Problem:** there is no action that links selected documents; every link in the Related documents field is
  picked by hand, 45 picks for 10 documents (211 scripted actions).
- **Validation:** browser-only agents completed it in 2 of 3 attempts (74 and 89 actions).
- **Reference feature (ours):** `tasks/paperless-p1-hostile-04/reference_fix.diff`.
- **Checker tests:** `tests/eval/test_paperless_checkers.py` covers this task's link checker.

## Files

- Seeds: `apps/paperless/seeds/`, with helpers `_lib.py`, `_p1_dates.py`, `_p1_links.py`, `_p1_asn.py`.
- Each task's folder, `tasks/paperless-p1-*/`: spec (`task.yaml`), checker, scripted solution and reference
  change (`reference_fix.diff`). Shared GUI helpers: `tasks/solution_lib/_paperless.py`.
- Preservation test: `tasks/app_checks/paperless/tag_create.py`.
- Task database dumps: `apps/paperless/snapshot/tasks/`.
