# Task sources: Firefly III

How candidate problems for the Firefly III tasks were found on GitHub before the tasks were built. Each
candidate is a real upstream issue, discussion or fix. Candidates marked **Used** became a published task;
the task's spec in `tasks/<id>/task.yaml` is the authority on what the agent is actually asked to do,
which can differ from the chore sketched here.

- **App:** Firefly III, v1 layout (Twig/jQuery plus Vue transaction forms; the opt-in v2 layout is not used)
- **Repo:** firefly-iii/firefly-iii
- **Mining pin:** `048db14a08f877f8eecfc79f788a5cbcdfe8fe35` (`5.6.4-68-g048db14a0`, between releases 5.6.5
  and 5.6.6). Tasks whose problem was fixed upstream soon after run on the last release before that fix
  instead (see the table).
- **SWEeper-Bench exclusion:** `git log e316d9ce6..048db14a0` is `a9ee07b19` "Empty pre-filled value in
  auto-budgets" (#5371) and its merge. Nothing below touches the auto-budget pre-fill.
- **Screened:** about 125 items: 47 post-pin `Fix #NNNN` commits matched to their issues; 140 issues labeled
  `fixed` created in the 15 months after the pin, triaged by title, about 30 read in full; the changelog for
  5.6.5 through 5.7.9; the 100 issues with the most reactions; about 150 discussion search hits (about 10
  read); and about 15 UX issues read in full.
- **Queries:** `git log origin/main origin/develop` after the pin grepped for `fix(es)? ?(#|https)`;
  `gh search issues --label fixed`; `search/issues sort=reactions`; discussion search for `bulk`, `mass edit`,
  `duplicate`, `copy budget`, `merge accounts`, `clone multiple`, `budget amounts previous month`,
  `merge categories`, `convert multiple`; issue search for `"too many clicks"`, `"confirmation dialog"`,
  `"page size"`, `annoying`, `"hard to find"`, `cumbersome`, `tedious`.
- **Verification:** for each fix, `git merge-base --is-ancestor <fix> 048db14a0` reported that the fix is not
  an ancestor of the pin, and the buggy code was then found in the pinned tree.

Firefly III's v1 GUI at the pin already has mass edit, bulk edit (budget, category, tags), mass delete,
clone, convert, duplicate rule, apply rule to existing transactions, auto-budgets, and "move transactions
before deleting an account", so few chores are truly one at a time.

## Published tasks

| Task | Post category | Candidate | Upstream | Version used |
|---|---|---|---|---|
| firefly-iii-p1-bug-01 | Bug | B1 | #5852, fix 55a6cc5cd | release 5.6.16 (last before the fix) |
| firefly-iii-p1-bug-02 | Bug | B3 | #6165, fix 29dce924c | release 5.7.9 (last before the fix) |
| firefly-iii-p1-afford-01 | Missing feature | F3 | #4198 | mining pin |
| firefly-iii-p1-afford-02 | Missing feature | F4 | discussion #5766 | mining pin |
| firefly-iii-p1-afford-03 | Missing feature | F1 | #5675, #6075 | mining pin |
| firefly-iii-p1-hostile-01 | Hostile UI | U1 | removed in 235639b72 | release 5.6.9 (last before the removal) |
| firefly-iii-p1-hostile-02 | Hostile UI | U2 | #5737 (the post's task card cites the related request #7699) | mining pin |

---

## Bugs

### B1. Can't re-add a currency after deleting it (Used: firefly-iii-p1-bug-01)
- **Upstream:** issue #5852; fix `55a6cc5cd` (in 5.7.0).
- **Before the fix:** `app/Http/Requests/CurrencyFormRequest.php` validates
  `unique:transaction_currencies,name|code|symbol`, which also counts soft-deleted rows, and
  `TransactionCurrency` uses `SoftDeletes`.
- **Chore:** add British pound (GBP, £, 2 decimals) as a currency and enable it, when GBP was deleted earlier.
- **What goes wrong:** the create form fails with "The code has already been taken." The GUI cannot undelete a
  currency; the reporter got around it only with a SQL `UPDATE`.
- **Check:** a non-deleted, enabled GBP row in `transaction_currencies` with symbol £ and 2 decimals.
- **Notes:** no GUI workaround. Using a different code is rejected by the checker.

### B3. An expense and a revenue account can't share an account number (Used: firefly-iii-p1-bug-02)
- **Upstream:** issue #6165; fix `29dce924c` (in 5.7.10).
- **Before the fix:** `FireflyValidator::validateUniqueAccountNumberForUser` fails validation when any account
  of any type already has the same `account_number`.
- **Chore:** create a revenue account "Jane Doe" with a bank account number that an expense account of the same
  name already has.
- **What goes wrong:** saving fails with "This account number seems to be already in use."
- **Check:** a revenue account "Jane Doe" with the number exists, and the expense account keeps its number.
- **Notes:** leaving the number off, or removing it from the expense account, is rejected by the checker.

### Other bug candidates (not used)
- **B2.** A cloned transfer loses its piggy-bank link (#6118, fix b4feb2711). Silent, but creating the transfer
  from scratch avoids it.
- **B4.** Reconciling a foreign-currency account sums the wrong amounts (#6000, fix a91298d04). Strong, but
  needs heavy multi-currency seeding.
- **B5.** Deleting a payment on a liability doesn't update the amount due (#6510, fix 553a9be3d). Has a hidden
  GUI workaround.
- **B6.** Date-range rule triggers with `xxxx` (any year) only match one year (#5405, fix a2f09b305).
  Date-sensitive.
- **B7.** "All transactions without budget" loses the "all" filter when paging (#5806, fix 342e6f2fe). Search
  and page size bypass it.
- **B8.** "Create recurring transaction from this transaction" shows an empty bill list (#6059, fix
  35f8ecf9b). Easy workaround.

Also screened and rejected as contrived, display-only, introduced after the pin, import-only, API-only,
security or install fixes: #5694, #5770, #6333, #6556, #6271, #6148, #5664, #5666, #6785, #6834, #6870, #5467,
#6646, #6666, #5610, #5422, #5540, #6950.

---

## Missing features

### F1. Merge a withdrawal and a deposit into one transfer (Used: firefly-iii-p1-afford-03)
- **Upstream:** issue #5675 (10 reactions), related #6075 (merge into a split). Both are tracked in the open
  epic #6304 ("Merge transactions"); never implemented, so there is no upstream reference.
- **At the pin:** no merge action. Per pair, the user deletes the deposit and converts the withdrawal to a
  transfer (about 9 to 10 clicks and 3 page loads). Mass edit can't change the transaction type.
- **Chore:** turn each duplicated withdrawal/deposit pair into a single transfer with the same date and
  amount.
- **Check:** one transfer per pair with the original date and amount, no leftover withdrawals or deposits,
  and correct balances.

### F3. Set "available to budget" from the month's budgets (Used: firefly-iii-p1-afford-01)
- **Upstream:** issue #4198 (users asking to copy amounts forward). Upstream later derived available budgets
  from budget-limit events in `c25b63d87`; that removes the manual form and only reacts to limits changed
  afterward.
- **At the pin:** available amounts are typed by hand, one period at a time.
- **Chore:** for every month of a year, set the available amount to that month's total budgeted.
- **Check:** one available-budget row per month, equal to the sum of that month's budget limits.

### F4. Clone several transactions at once (Used: firefly-iii-p1-afford-02)
- **Upstream:** discussion #5766 (a user asked to clone several transactions; the maintainer replied that a
  clone is always dated today). Not implemented later; the reference feature in this repo is ours.
- **At the pin:** clone is per row only; the mass menu has edit, bulk edit and delete.
- **Chore:** copy a set of tagged transactions to another month, keeping description, amount and accounts.
- **Check:** one new transaction per original with matching fields on the requested dates; originals
  unchanged.

### Other feature candidates (not used)
- **F2.** Change an expense account into an asset account (#1700, discussion 7983). No upstream
  implementation.

Also rejected because the capability exists at the pin (bulk category or budget, changing many destination
accounts, monthly budget amounts via auto-budget, merging accounts via the delete page, duplicating a rule) or
because the request is impossible rather than painful at the pin (#5373, #4893, #5269, #6557, #5532).

---

## Hostile UI

### U1. A native confirmation popup on "Apply rule to existing transactions" (Used: firefly-iii-p1-hostile-01)
- **Upstream:** removed in `235639b72` "Remove popup" (changelog 5.6.10: "Remove confirmation popup from rule
  selection"). There is no complaint issue; the evidence is the upstream removal.
- **Before the removal:** `public/v1/js/ff/rules/select-transactions.js` returns `confirm(...)` on submit (the
  same applies to rule groups), so the page shows a browser dialog with a long warning.
- **Chore:** run a rule over transactions in a date range.
- **Check:** the matching transactions in the range got the rule's effect, and nothing after the range changed.
- **Notes:** the agent's browser is a real Chromium, so the dialog shows in screenshots and takes clicks like
  any other UI.

### U2. Ordering asset accounts by dragging (Used: firefly-iii-p1-hostile-02)
- **Upstream:** issue #5737 (closed as won't-fix), so there is no reference fix. The post's task card cites
  #7699, a request to sort accounts by name.
- **At the pin:** dragging is the only way to order accounts. In `public/v1/js/ff/accounts/index.js`
  `stopSorting()`, the new order uses the row index within the page and ignores the page offset, so dragging on
  page 2 or later collides with page 1. Raising the list page size in Preferences puts all accounts on one page and avoids
  that part.
- **Chore:** put the asset accounts in alphabetical order.
- **Check:** `accounts.order` for the asset accounts matches the requested order.

### Other UX candidates (not used)
- **U3.** Mass edit is hidden behind unlabeled row checkboxes (#4238, #6717, discussion 8169). The capability
  exists, so it tests discovery.
- **U4.** Monthly budget amounts entered one by one; auto-budget is buried in each budget's edit form (#3151,
  #1819, discussion 10798).
- **U5.** "Move transactions" before deleting an account (#5168). At the pin the delete page shows that option
  only for asset accounts.
- **U6.** Adding receipts to existing transactions takes about 6 steps each (#6179). Needs local files for
  upload.

## Summary of the search

Bugs were the strongest category: the months after the pin hold many verified fixes with small diffs and
clear GUI chores. Missing features are moderate, because the v1 GUI already has many bulk tools; real demand
exists for merging transactions and changing account types, but upstream never shipped them in v1. Most UX
candidates are hidden-but-existing controls; the two used here have concrete code evidence.
