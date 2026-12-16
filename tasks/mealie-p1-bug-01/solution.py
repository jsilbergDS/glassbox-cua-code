"""Scripted GUI path: Data Management > Foods > Combine, once per duplicate pair."""
from _mealie import login, merge_foods, visit

PAIRS = [("scallion", "green onion"), ("garbanzo beans", "chickpeas"), ("cilantro", "coriander")]


def solve(ui):
    login(ui)
    visit(ui, "/group/data/foods", ready="table")
    for src, dst in PAIRS:
        merge_foods(ui, src, dst)
    return "combined"
