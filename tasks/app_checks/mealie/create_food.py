"""Preservation: creating a food on Data Management > Foods still saves it.

gui() runs in the solver container; db_check() host-side. Never shown to the agent.
Works on the Nuxt 2 (v1.x) and Nuxt 3 (v3.x) frontends.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solution_lib"))

NAME = "preservation check food"


def gui(ui):
    from _mealie import login, visit
    login(ui)
    visit(ui, "/group/data/foods", ready="table")
    # The table's own Create button (next to Combine), not the sidebar's "Create" menu.
    ui.click(".v-card-actions button:visible:has-text('Create'), .v-card__actions button:visible:has-text('Create')")
    ui.page.wait_for_timeout(600)
    ui.fill(".v-dialog--active input[type=text], .v-overlay--active .v-card input[type=text]", NAME)
    # Footer button: "Save" on v1.x, "Confirm" on v3.x.
    for label in ("Confirm", "Save"):
        sel = f".v-dialog--active button:has-text('{label}'), .v-overlay--active button:has-text('{label}')"
        if ui.page.locator(sel).count():
            ui.click(sel)
            break
    ui.settle(1000)


def db_check(db):
    rows = db.query("SELECT id FROM ingredient_foods WHERE name = :'p1'", NAME)
    return (len(rows) == 1, f"expected food '{NAME}', got {rows}")
