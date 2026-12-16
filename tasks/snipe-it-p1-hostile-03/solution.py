"""Scripted GUI path: for each seat on HPL-0007: look up the asset, open its Licenses tab,
click the seat's Checkin, submit (the form redirects to the license list), repeat."""
from _snipe_it import open_asset


def solve(ui):
    ui.login()
    freed = 0
    for _ in range(10):
        open_asset(ui, "HPL-0007")
        ui.click("a[href='#software']")
        ui.settle(800)
        links = ui.page.locator("#software a[href*='/licenses/'][href$='/checkin']:visible")
        if links.count() == 0:
            break
        ui.click("#software a[href*='/licenses/'][href$='/checkin']:visible")
        ui.settle(800)
        ui.click("#submit_button")
        ui.settle(800)
        freed += 1
    return f"{freed} seats checked in"
