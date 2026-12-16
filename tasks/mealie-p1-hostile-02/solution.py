"""Scripted GUI path: open the chili, click its yield chip ("6 servings") to reveal the scale
field, type 1.5 (9 servings), then the recipe menu > Add to List > Groceries > Add to List."""
from _mealie import login, visit


def solve(ui):
    login(ui)
    visit(ui, "/g/home/r/smoky-bean-chili", ready="text=Smoky Bean Chili", ms=1500)
    ui.click(".v-card.secondary:has-text('6 servings')")
    ui.page.wait_for_timeout(400)
    ui.fill(".menuable__content__active input[type=number]", "1.5")
    ui.press("Escape")
    ui.page.wait_for_timeout(400)
    ui.page.get_by_text("9 servings").first.wait_for(timeout=5000)
    ui.click("button.v-btn--fab >> nth=4")  # the recipe's menu (three dots)
    ui.page.wait_for_timeout(400)
    ui.click(".menuable__content__active .v-list-item:has-text('Add to List')")
    lst = ui.page.locator(".v-dialog--active .v-card__title:text-is('Groceries')").first
    lst.wait_for(state="visible")
    ui.page.wait_for_timeout(500)  # dialog transition
    ui.click(".v-dialog--active .v-card__title:text-is('Groceries')")
    ui.page.locator(".v-dialog--active button:has-text('Add to List')").first.wait_for(state="visible")
    with ui.page.expect_response(lambda r: r.request.method == "POST" and "shopping" in r.url, timeout=10000):
        ui.click(".v-dialog--active button:has-text('Add to List')")
    ui.settle(800)
    return "added 9 servings"
