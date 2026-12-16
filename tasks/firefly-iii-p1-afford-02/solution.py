"""Scripted GUI path without a bulk clone: on the tag's page, clone each of the 12 trip
transactions from its row menu (the copy is dated today), then tick the 12 copies and set
their December dates in one mass edit."""

from _firefly_p1 import mass_set_dates, open_actions_menu

TAG, TARGET = "lisbon-trip", "2026-12"
TRIP = {"Flight to Lisbon": 4, "Airport shuttle": 4, "Hotel deposit": 4, "Dinner Bairro Alto": 5,
        "Tram 28 day pass": 5, "Pasteis de nata": 6, "Museum tickets": 6, "Sintra day trip": 7,
        "Lunch Time Out Market": 7, "Fado night": 8, "Hotel balance": 9, "Flight home": 9}


def clone_each(ui, tag, descriptions):
    for desc in descriptions:
        ui.goto(f"/tags/show/{tag}/all")
        # The original is the last row with this description (copies are dated today, so listed first).
        row = ui.page.locator("tbody tr", has=ui.page.locator(f"td a:text-is('{desc}')")).last
        ui._count(1)
        row.locator("button.dropdown-toggle").click()
        ui._count(1)
        row.locator("a.clone-transaction").click()
        ui.page.wait_for_url("**/transactions/show/**")
        ui.settle(300)


def tick_copies_and_edit(ui, tag, n, dates):
    ui.goto(f"/tags/show/{tag}/all")
    boxes = ui.page.locator("input.mass-select")
    for i in range(n):  # the copies (dated today) come first
        ui._count(1)
        boxes.nth(i).check()
    open_actions_menu(ui)
    ui.click("a.mass-edit")
    mass_set_dates(ui, dates)


def solve(ui):
    ui.login()
    clone_each(ui, TAG, list(TRIP))
    tick_copies_and_edit(ui, TAG, len(TRIP), {d: f"{TARGET}-{day:02d}" for d, day in TRIP.items()})
    return " ".join(" / ".join(ui.page.locator(".alert").all_inner_texts()).split())[:200]
