# Task sources: Paperless-ngx

How candidate problems for the Paperless-ngx tasks were found on GitHub before the tasks were built. Each
candidate is a real upstream issue, discussion or fix. Candidates marked **Used** became a published task;
the task's spec in `tasks/<id>/task.yaml` is the authority on what the agent is actually asked to do, which
can differ from the chore sketched here.

- **Repo:** paperless-ngx/paperless-ngx
- **Pin:** `31caf01ae54db185fd29190a9ab73105a4b1ee90` (tag v3.3.3). All four published tasks run at this pin.
- **SWEeper-Bench:** Paperless-ngx is not in it, so nothing is excluded on that basis.
- **Screened:** about 150 closed bug issues (38 checked in depth: closing PR, merge commit, ancestry against the
  pin, and whether reverting the fix at the pin applies cleanly); the titles of all 2,596 Feature Request
  discussions sorted by upvotes (25 read in full); and the 25 commits on `dev` after the pin. About 40 fix or
  implementing commits were checked with `git merge-base --is-ancestor` and `git revert -n` at the pin.
- **Queries:** `gh issue list --state closed --label bug`; `gh issue list --state open` (it returned no
  issues: the project keeps no open issues and turns unconfirmed reports into discussions); GraphQL
  `discussions(categoryId: Feature Requests)`, all pages, sorted by upvotes; GraphQL
  `closedByPullRequestsReferences` for each candidate issue; `git log 31caf01..origin/dev`; a keyword grep
  over the discussion titles (`bulk|select all|click|confirm|per page|one by one|...`); and greps of the pinned
  tree to confirm each capability is missing.

The pin was only a few days older than upstream `dev`, so almost every real bug had already been fixed before
the pin and could only be reintroduced by a revert. The four published Paperless tasks are all missing
features that were never built upstream; the reference features in this repo are ours.

## Published tasks

| Task | Post category | Candidate | Upstream |
|---|---|---|---|
| paperless-p1-afford-01 | Missing feature | F1 | discussion #11282 |
| paperless-p1-afford-03 | Missing feature | F9 | discussion #10490 |
| paperless-p1-hostile-02 | Missing feature | F10 | discussions #2706, #14077 |
| paperless-p1-hostile-04 | Missing feature | F2 | discussion #13896 |

The ids of the last two say `hostile`, but all four are missing-feature tasks: ids were fixed before the final
grouping.

---

## Missing features

### F1. Bulk-set the document date of several documents (Used: paperless-p1-afford-01)
- **Upstream:** discussion #11282 (closed for low activity; the reporter cites "hundreds of documents" at
  onboarding), duplicate #4834. Never implemented.
- **At the pin:** the `BulkEditSerializer` methods include no date method, and the bulk editor has no date
  control. Each document is opened, its date changed and saved.
- **Chore:** set the document date of a set of tagged receipts to one date.
- **Check:** exactly those documents have the new date; others unchanged.

### F2. Link the selected documents to each other (Used: paperless-p1-hostile-04)
- **Upstream:** discussion #13896 (open).
- **At the pin:** `bulk_edit.py` has no link method, and bulk "set custom field value" gives every document
  the same value, so documents cannot be linked to their own peers. Every link in the Related documents field
  is picked by hand.
- **Chore:** link each of a group of documents to all the others.
- **Check:** for each document, the Related documents field holds the set of the others.

### F9. Assign archive serial numbers to many documents in a row (Used: paperless-p1-afford-03)
- **Upstream:** discussion #10490. Never implemented.
- **At the pin:** archive serial numbers are set one document at a time on each document's page; the bulk
  editor, workflows and the list cannot assign them.
- **Chore:** give a set of documents consecutive serial numbers in date order, continuing after the last one.
- **Check:** the documents hold consecutive numbers in date order; nothing else changed.

### F10. Merge duplicate correspondents (Used: paperless-p1-hostile-02)
- **Upstream:** discussions #2706 and #14077. Never implemented.
- **At the pin:** no merge. For each duplicate, the user filters the documents by it, selects them,
  bulk-sets the kept correspondent, then deletes the duplicate.
- **Chore:** merge several duplicate correspondents into their kept names.
- **Check:** every document of a duplicate now has the kept correspondent, and the duplicates are gone.
- **Notes:** first screened out because one merge takes only about 8 actions; the task uses five duplicates.

### Other feature candidates (not used)
- **F3.** Merge documents as versions of one document (discussion #13252; implemented before the pin in
  `e389298aab`). The revert is heavy.
- **F4.** "Select all" across pages in management lists (discussion #11826; implemented before the pin).
- **F5.** Keep "select all" when deselecting one document (discussion #14105; implemented before the pin).
- **F6.** Find duplicate documents in the GUI (discussion #13619; implemented before the pin, with a database
  migration).
- **F7.** Add a new option to a select custom field from the document editor (discussion #13419). Easy
  workaround.
- **F8.** "Delete and next" while walking the inbox (discussion #12850). Bulk delete is a workaround.

Also rejected: CSV export (#1796, a file rather than database state), multiple correspondents (#437, a schema
change), #11963, #11107, bulk rename (#499/#3888, doable with a workflow), delete all tasks (#12933, exists),
and bulk custom-field values (#7231, old and well known).

---

## Bug candidates (none used)

Almost all of these were fixed before the pin and would need a revert:
- **B1.** Editing nested tags silently drops parent and child tags (#13970).
- **B2.** A title-only search combined with a date filter widens to title and content (#14436).
- **B3.** "Auto-remove inbox tags on save" leaves nested children of the inbox tag (#14049).
- **B4.** A workflow that sets the title and removes the trigger tag does not persist the title (#12660).
- **B5.** Tag barcodes ignored on single-document scans with tag-barcode split on (#14495, fixed after the
  pin). Needs fixture PDFs and uploads.
- **B6.** Enter inside a custom field adds an empty row instead of saving (#12815).
- **B7.** "Add Field" is missing on the custom-fields page when none exist yet (#13421).
- **B8.** The workflow dialog becomes unsavable after one validation error (#13468, #13551).

Also screened: 13376, 13331, 12699, 13643, and cosmetic, read-only, performance or permission items (13456,
13517, 12596, 13900, 13944, 13892, 14230, 14240, 14278, 13879, 13541, 13302, 14477).

## Hostile UI candidates (none used)

- **U1.** Workflow tag fields force-include parent tags, so a single child tag cannot be targeted (discussion
  #11300; improved after the pin in `a4003df7e8`). Has a known workaround (un-nest the tags, set up the
  workflow, re-nest them).
- **U2.** Fast typing plus Enter in global search does nothing (#13864, fixed before the pin).
- **U3.** The advanced search field drops typed characters (#13598, fixed before the pin). Timing-dependent.
- **U4.** Upload is reachable only from the dashboard widget or drag and drop (improved after the pin in
  `c105486b6a`).
- **U5.** The selection silently shrinks after "select all" plus one deselect (same as F5).
- **U6.** Management lists capped at 25 rows per page (discussion #11829, #13643; fixed before the pin).

## Summary of the search

Paperless-ngx triages fast and keeps no open issues, so at a recent pin almost every real bug was already
fixed. The tasks therefore come from long-standing feature requests that were never built: each is doable in
the GUI one document at a time but long, and an agent that can edit the source can add a bulk action.
