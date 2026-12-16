"""Scripted variant path with the reference feature: withdrawals list -> tick the eight
"Standing order Holiday Fund" rows -> Actions -> Merge into transfers (each one's matching
deposit into Holiday Fund is found and removed)."""

from _firefly_p1 import open_actions_menu


def solve(ui):
    ui.login()
    ui.goto("/transactions/withdrawal/all")
    rows = ui.page.locator("tbody tr", has=ui.page.locator("td a:text-is('Standing order Holiday Fund')"))
    assert rows.count() == 8, rows.count()
    for i in range(rows.count()):
        ui._count(1)
        rows.nth(i).locator("input.mass-select").check()
    open_actions_menu(ui)
    ui.click("a.mass-merge")
    ui.page.wait_for_load_state("load")
    ui.settle(1500)
    return " ".join(" / ".join(ui.page.locator(".alert").all_inner_texts()).split())[:200]
