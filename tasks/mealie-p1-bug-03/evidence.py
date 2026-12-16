"""GUI evidence: delete Sam's account as a user would, then look at the users list again."""
from _mealie import delete_row, login, toast_text, visit


def solve(ui):
    login(ui)
    visit(ui, "/admin/manage/users", ready="td:text-is('sam.rivera@test.com')")
    delete_row(ui, "sam.rivera@test.com")
    toast = toast_text(ui)
    visit(ui, "/admin/manage/users", ready="td:text-is('tess.holm@test.com')")
    still = ui.page.locator("td:text-is('sam.rivera@test.com')").count() > 0
    return {"failure_visible": still,
            "observed": f"users list: {'Sam still listed' if still else 'Sam gone'}; toast: {toast[:100] or 'none'}"}
