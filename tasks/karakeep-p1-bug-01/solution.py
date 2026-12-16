"""Scripted GUI path: search "sourdough", load every page of results, Bulk Edit, Select
All, Add to List -> Baking. On the pinned version search returns only the 20 newest
matches (no Load More), so only 20 of the 31 are added."""
from _karakeep import bulk_add_to_list, bulk_select_all, cards, load_all, login, search


def solve(ui):
    login(ui)
    search(ui, "sourdough")
    load_all(ui)
    shown = len(cards(ui))
    selected = bulk_select_all(ui)
    bulk_add_to_list(ui, "Baking")
    return f"search showed {shown} bookmarks, {selected} selected and added to Baking"
