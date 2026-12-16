"""Scripted GUI path: Admin > Users > Sam Rivera's delete button > Confirm."""
from _mealie import delete_row, login, visit


def solve(ui):
    login(ui)
    visit(ui, "/admin/manage/users", ready="td:text-is('sam.rivera@test.com')")
    delete_row(ui, "sam.rivera@test.com")
    return "deleted Sam"
