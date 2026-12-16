"""Variant with the reference feature: Data Management > Units, select all on the page, bulk
Delete, Confirm, with Rows per page set to All."""
from _mealie import bulk_delete_all, login


def solve(ui):
    login(ui)
    n = bulk_delete_all(ui, "/group/data/units")
    return f"bulk-deleted {n} units"
