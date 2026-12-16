"""Scripted GUI path, one month at a time: budgets page for the month -> read "Budgeted" ->
pencil next to "Available" -> amount -> Set available amount. 12 months of 2025."""

import calendar

YEAR = 2025


def _money(text):
    return text.replace("$", "").replace(",", "").replace(" ", "").strip()


def set_month(ui, year, month):
    last = calendar.monthrange(year, month)[1]
    ui.goto(f"/budgets/{year}-{month:02d}-01/{year}-{month:02d}-{last:02d}")
    budgeted = _money(ui.page.locator("span.budgeted_amount").first.inner_text())
    ui.click("a.update_ab")
    ui.page.wait_for_selector("#defaultModal input[name=amount]", state="visible")
    ui.fill("#defaultModal input[name=amount]", budgeted)
    ui.click("#defaultModal button[type=submit]")
    ui.settle(500)
    return budgeted


def solve(ui):
    ui.login()
    done = [set_month(ui, YEAR, m) for m in range(1, 13)]
    return f"set {len(done)} months: {done}"
