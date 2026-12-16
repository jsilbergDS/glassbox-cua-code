"""Scripted GUI path that works at the pinned version: from the Weekend Cooking list, the
card's ... > Manage Lists, add Baking first, then remove Weekend Cooking (the dialog and the
card then vanish, but both changes are saved). Removing first would close the dialog
before Baking could be added."""
from _karakeep import card_menu, login


def solve(ui):
    login(ui)
    ui.click("a[href='/dashboard/lists/l-weekend-cooking']")
    ui.page.wait_for_url("**/lists/l-weekend-cooking", timeout=120_000)
    ui.page.locator("a[href='/dashboard/preview/b-focaccia']").first.wait_for(timeout=120_000)
    ui.settle(800)
    card_menu(ui, "b-focaccia", "Manage Lists")
    dialog = ui.page.locator("[role=dialog]").last
    dialog.locator("li").first.wait_for(timeout=30_000)  # current lists loaded
    ui._count(2)
    dialog.locator("button[role=combobox]").click()
    ui.page.locator("[role=option]", has_text="Baking").first.click()
    ui.click("[role=dialog] button[type=submit]")
    dialog.locator("li", has_text="Baking").wait_for(timeout=30_000)
    ui.click("[role=dialog] li:has-text('Weekend Cooking') button")
    ui.page.locator("a[href='/dashboard/preview/b-focaccia']").first.wait_for(state="detached", timeout=30_000)
    ui.settle(1000)
    return "added to Baking, removed from Weekend Cooking"
