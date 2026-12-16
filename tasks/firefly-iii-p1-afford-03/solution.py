"""Scripted GUI path with existing features, done the ordinary way: convert each of the ten
"to Savings" withdrawals into a transfer to the Savings asset account (convert page: pick
the destination, submit), then tick the ten "from Checking" deposits and mass-delete them.
(The only shorter route at the pin is a convert-to-transfer rule plus a delete rule, applied
to existing transactions: solution_rules.py, 44 steps.)"""

import re

from _firefly_p1 import open_actions_menu


def group_ids(ui, list_path, description):
    ui.goto(list_path)
    ids = []
    for a in ui.page.locator(f"tbody td a:text-is('{description}')").all():
        m = re.search(r"/transactions/show/(\d+)", a.get_attribute("href") or "")
        if m:
            ids.append(int(m.group(1)))
    return ids


def solve(ui):
    ui.login()
    withdrawals = group_ids(ui, "/transactions/withdrawal/all", "Online transfer to Savings")
    assert len(withdrawals) == 10, withdrawals
    for gid in withdrawals:
        ui.goto(f"/transactions/convert/transfer/{gid}")
        # Asset options read "Savings ($2,150.00)" (name and balance).
        sel = "select[name^='destination_id[']"
        value = ui.page.locator(f"{sel} option", has_text=re.compile(r"^Savings \(")).first.get_attribute("value")
        ui.select(sel, value=value)
        ui.click("#transaction-btn")
        ui.page.wait_for_url("**/transactions/show/**")
        ui.settle(200)
    deposits = group_ids(ui, "/transactions/deposit/all", "Online transfer from Checking")
    assert len(deposits) == 10, deposits
    ui.click("input.select-all")
    open_actions_menu(ui)
    ui.click("a.mass-delete")
    ui.page.wait_for_url("**/transactions/mass/delete/**")
    ui.click("input[type=submit][name=submit]")
    ui.settle(1000)
    return " ".join(" / ".join(ui.page.locator(".alert").all_inner_texts()).split())[:200]
