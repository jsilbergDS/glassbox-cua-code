"""Scripted GUI path (on the clean app, i.e. with upstream's Move To Top, e6aadc49): for each
Baking recipe, open it, Edit, instructions New, type the step, its menu > Move To Top, Save.
On the app as shipped the last two become a long drag of the new step to the top."""
from _mealie import login, visit

SLUGS = ["sourdough-sandwich-loaf", "lemon-drizzle-cake", "chocolate-chip-cookies",
         "blueberry-muffins", "apple-crumble", "cheese-scones"]
TEXT = "Preheat the oven."


def solve(ui):
    login(ui)
    for slug in SLUGS:
        visit(ui, f"/g/home/r/{slug}", ready="button.v-btn--fab", ms=1200)
        ui.click("button.v-btn--fab >> nth=2")  # Edit
        ui.page.locator("button:visible:has-text('Save')").first.wait_for()
        steps = ui.page.locator(".list-group-item:has(textarea)")
        before = steps.count()
        ui.click("button.my-2:visible:has-text('New')")  # the instructions' New button
        ui.page.wait_for_function(f"document.querySelectorAll('.list-group-item textarea').length > {before}")
        new = steps.nth(before)
        ui.fill(f".list-group-item:has(textarea) >> nth={before} >> textarea", TEXT)
        new.locator("button").nth(1).click()  # the step's ... menu
        ui._count(1)
        ui.page.wait_for_timeout(300)
        ui.click(".menuable__content__active .v-list-item:has-text('Move To Top')")
        ui.page.wait_for_timeout(300)
        with ui.page.expect_response(lambda r: r.request.method in ("PUT", "PATCH") and "/api/recipes/" in r.url):
            ui.click("button:visible:has-text('Save')")
        ui.settle(500)
    return "added and moved the step in 6 recipes"
