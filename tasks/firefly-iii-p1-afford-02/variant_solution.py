"""Scripted variant path with the reference feature: tag page -> select all -> Actions ->
Clone selected -> mass edit of the copies: November dates -> Update."""

from _firefly_p1 import mass_set_dates, open_actions_menu

TAG, TARGET = "porto-weekend", "2026-11"
TRIP = {"Train to Porto": 14, "Guesthouse": 14, "Francesinha dinner": 14, "Port cellar tour": 15,
        "Metro card": 15, "Bookshop": 15, "River cruise": 16, "Lunch Bolhao": 16, "Souvenirs": 16,
        "Train home": 16}


def solve(ui):
    ui.login()
    ui.goto(f"/tags/show/{TAG}/all")
    ui.click("input.select-all")
    open_actions_menu(ui)
    ui.click("a.mass-clone")
    ui.page.wait_for_url("**/transactions/mass/edit/**")
    # Both trip rows named "Train ..." are distinct; every description maps to one day.
    mass_set_dates(ui, {d: f"{TARGET}-{day:02d}" for d, day in TRIP.items()})
    return " ".join(" / ".join(ui.page.locator(".alert").all_inner_texts()).split())[:200]
