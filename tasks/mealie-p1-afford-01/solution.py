"""Scripted GUI path. As shipped (v1.1.1) the foods table has no bulk actions: for every food
the row's delete button and Confirm (2 actions each, ~195 foods, reloading after each page
because deleted rows stay listed). With the reference feature the page has an Actions menu,
and a user would select all and bulk delete instead."""
from _mealie import bulk_delete_all, delete_all_rows, login, visit


def solve(ui):
    login(ui)
    visit(ui, "/group/data/foods", ready="table tbody tr:has(button)", ms=1000)
    if ui.page.locator(".v-card__actions button:has-text('Actions')").count():
        return f"bulk-deleted {bulk_delete_all(ui, '/group/data/foods')} foods"
    return f"deleted {delete_all_rows(ui, '/group/data/foods')} foods one by one"
