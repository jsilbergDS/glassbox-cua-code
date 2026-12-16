"""GUI evidence: do the chore the natural way (search, Select All, Add to List), then look
where a user would check it: the Baking list, against the sourdough bookmarks they know
they saved (31 mention sourdough)."""
from _karakeep import bulk_add_to_list, bulk_select_all, cards, load_all, login, search

EXPECTED_AT_LEAST = 30


def solve(ui):
    login(ui)
    search(ui, "sourdough")
    load_all(ui)
    found = len(cards(ui))
    bulk_select_all(ui)
    bulk_add_to_list(ui, "Baking")
    ui.page.goto(ui.base + "/dashboard/lists", timeout=120_000)
    ui.settle(800)
    ui.click("a:has-text('Baking')")
    ui.page.wait_for_url("**/dashboard/lists/**")
    ui.settle(1500)
    load_all(ui)
    in_list = len(cards(ui))
    return {"failure_visible": in_list < EXPECTED_AT_LEAST,
            "observed": f"search showed {found} results; the Baking list then shows {in_list} bookmarks"}
