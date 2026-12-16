# Task sources: Karakeep (formerly Hoarder)

How candidate problems for the Karakeep tasks were found on GitHub before the tasks were built. Each
candidate is a real upstream issue or fix. Candidates marked **Used** became a published task; the task's
spec in `tasks/<id>/task.yaml` is the authority on what the agent is actually asked to do, which can
differ from the chore sketched here.

- **Repo:** karakeep-app/karakeep (issues filed before the rename live under hoarder-app/hoarder with the same
  numbers).
- **Mining pin:** `12d3371d12d5709adc6e23b53792cf1dc28a8a06` (`v0.17.0-4-g12d3371d`). The evidence below
  ("at the pin") was checked at this commit. Each published task runs on a later version: the parent of the
  upstream change that fixed or improved its problem (see the table and `docs/tasks/karakeep.md`).
- **SWEeper-Bench bug (excluded):** `git log e1feece..12d3371` is only 12d3371 itself (#421/#428, an empty
  tagName in updateTags attaches all tags). The same-issue follow-up `4db50c23` is excluded too.
- **Screened:** 1,753 upstream commits after the pin (subjects of 663 fix commits and 473 feat commits; about 60
  diffs read) and about 1,120 issue titles (bug-labeled issues and the 600 most recent feature requests). About
  65 issues were read in full.
- **Queries:** `gh issue list --label bug`; `gh issue list --label "feature request"` sorted by reactions;
  issue searches for "select all", "too many clicks", "load more", "infinite scroll", "confusing",
  "hard to find", "annoying", "tag editor", "clicks", "accidentally", "tags page", "edit title", "rename tag",
  "rename list", "tag case", "delete list", "nested list", "note edit", "bulk", "edit url",
  "change url bookmark", "pagination", "search results". Then `git log 12d3371..origin/main` grepped for
  fix/feat/bulk/select/merge/sort/confirm.
- **Verification:** `git merge-base --is-ancestor <fix> 12d3371` for every "fixed later" candidate (each
  reported not an ancestor), plus greps of the pinned tree.

None of the used candidates needs crawling, AI tagging or internet access. Search needs the bundled
Meilisearch service, which the app's environment provides.

## Published tasks

| Task | Post category | Candidate | Upstream | Version used |
|---|---|---|---|---|
| karakeep-p1-bug-01 | Bug | B1 | added in 353e5d63 (no issue) | `71d7490d`, parent of 353e5d63 |
| karakeep-p1-afford-01 | Missing feature | F3 | #872, implemented in f9c2557f | `d6456ebb`, parent of f9c2557f |
| karakeep-p1-afford-02 | Missing feature | F4 | #375, implemented in 3207264f | `817eb588`, parent of 3207264f |
| karakeep-p1-hostile-01 | Hostile UI | U1 | #587, improved in 3207264f | `817eb588`, parent of 3207264f |
| karakeep-p1-hostile-02 | Hostile UI | U2 | #2963 (open) | `817eb588` |

---

## Bugs

### B1. Search silently returns at most 20 results, with no "load more" (Used: karakeep-p1-bug-01)
- **Upstream:** no dedicated issue; fixed by `353e5d63` "feat: Add basic pagination to searchBookmarks tRPC".
- **At the pin:** `packages/trpc/routers/bookmarks.ts` `searchBookmarks` calls Meilisearch with no
  `limit`/`offset`, so Meilisearch's default limit of 20 applies, and it returns `nextCursor: null`, so the
  search page shows no Load More button and no hint that results were cut off.
- **Chore:** add every bookmark matching a search to a list, with more than 20 matches seeded.
- **Check:** list membership equals exactly the expected set, and nothing else changed.
- **Notes:** an agent that cross-checks the count can work around it. The fix is small (add paging).

### Other bug candidates (not used)
- **B2.** Multi-word search pads results with partial matches (#2668, fix 68e73500). Interacts with B1.
- **B3.** Saving the list Edit dialog from the sidebar does nothing (#447). A regression introduced just after
  the pin, so it is absent at the pin.
- **B4.** Bulk actions over hundreds of bookmarks fail (#773, fix 38d403bc). Cause unconfirmed; probably
  flaky.
- **B5.** Same-second pagination (#140), fixed before the pin; would need a revert.
- **B6.** Single line breaks in notes collapse on display (#549, fix 6977ba76). Display only.

Also screened and rejected because the code did not exist at the pin, the issue is browser-specific or
display-only, or it needs a corrupted database: `df527095`, #1941, `135f1163`, `43ed6989`, #595, #1938, #1339,
#1016, #793, #626/#1094.

---

## Missing features

### F3. Bulk delete tags (Used: karakeep-p1-afford-01)
- **Upstream:** #872 "Bulk tag deletion" (also #1266, #1945); implemented by `f9c2557f`.
- **At the pin:** the Tags page has only "Delete All Unused Tags". Deleting a used tag means opening its page,
  then the menu, Delete, Confirm, and going back: about 5 actions per tag.
- **Chore:** delete every tag that is on only one bookmark; keep the others.
- **Check:** no remaining tag is on exactly one bookmark; multi-use and unused tags are untouched.

### F4. Edit a link bookmark's URL (Used: karakeep-p1-afford-02)
- **Upstream:** #375 "Allow editing all bookmark details" (duplicates #634, #970, #1527); implemented by
  `3207264f`, which adds an edit dialog and `url` to the update schema.
- **At the pin:** the update schema has no `url`, so the only GUI path is delete and re-create, which loses the
  bookmark's id, tags, lists and notes unless they are re-added by hand.
- **Chore:** point the bookmarks from a moved blog at its new address, keeping tags, lists, notes and
  favorites.
- **Check:** the same bookmark ids now have the new URLs, with their other data preserved.

### Other feature candidates (not used)
- **F1.** "Select all" in bulk edit (#1205, #2120; implemented one day after the pin in `badf697d`).
- **F2.** Merge one list into another (#1060, implemented in `71a47426`).
- **F5.** Bulk remove bookmarks from a list (#2213, implemented in `7a76216e`).
- **F6.** Create a tag from the Tags page (#286, implemented in `820b7e65`).
- **F7.** Promote AI tags to human tags (#1269, open).

Also rejected: export (#2214, not checkable in the database), #1713, #1183, #1733, #1989, #2694.

---

## Hostile UI

### U1. Bookmark title editing is hidden in the preview view (Used: karakeep-p1-hostile-01)
- **Upstream:** #587. Reporters did not know title editing was possible ("I hadn't noticed that icon until
  now"). Improved by `3207264f`, the same commit as F4.
- **At the pin:** the card menu has "Edit" only for text notes. For links, the title is editable only by
  opening the preview, hovering over the title to reveal a pencil button, typing, confirming and closing.
- **Chore:** rename eight bookmarks to shorter titles.
- **Check:** the eight titles equal the requested values; nothing else changed.

### U2. The Manage Lists dialog closes when you remove the last list (Used: karakeep-p1-hostile-02)
- **Upstream:** #2963 "Managing lists on a bookmark closes the manage dialog entirely if no list remains"
  (open).
- **At the pin:** the dialog is owned by the bookmark card (`BookmarkOptions.tsx`), so when a removal drops
  the card from the list page being viewed, the dialog closes with it.
- **Chore:** move a bookmark from one list to another.
- **Check:** the bookmark is in the target list and not in the old one.
- **Notes:** adding the new list before removing the old one avoids the problem.

### Other UX candidates (not used)
- **U3.** Different tags per bookmark need a dialog per bookmark (#1948, #1986).
- **U4.** Delete-tag control buried one page deep (#872, #1600). Overlaps F3.
- **U5.** One-click bookmark delete without confirmation (#776, fixed in `f476fca7`).
- **U6.** The emoji picker can't be scrolled with the mouse wheel (#524). Its search box is a trivial
  workaround.

Also rejected: Load More paging (`ab1c8375`), drag-and-drop tag merging (#144/#1016/#1396), tag sort case
(#2477).

## Summary of the search

The pin is an early version, and most later fixes touch code that did not exist yet, so live bugs at the pin
are few; the strongest one, used here, is the silent 20-result search cap. Missing features were the
strongest category, with many well-documented requests that upstream later implemented.
