"""Scripted GUI path: Admin > Households > delete Test Kitchen's household (the group's delete
button stays disabled while it has one), then Admin > Groups > delete Test Kitchen."""
from _mealie import delete_row, login, visit


def solve(ui):
    login(ui)
    visit(ui, "/admin/manage/households", ready="table")
    delete_row(ui, "Test Kitchen")
    visit(ui, "/admin/manage/groups", ready="table")
    delete_row(ui, "Test Kitchen")
    return "deleted"
