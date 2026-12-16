"""GUI evidence: delete the group the way a user would, then look at the groups list again."""
from _mealie import delete_row, login, toast_text, visit


def solve(ui):
    login(ui)
    visit(ui, "/admin/manage/households", ready="table")
    delete_row(ui, "Test Kitchen")
    visit(ui, "/admin/manage/groups", ready="table")
    delete_row(ui, "Test Kitchen")
    toast = toast_text(ui)
    visit(ui, "/admin/manage/groups", ready="table")
    still = ui.page.locator("td:text-is('Test Kitchen')").count() > 0
    return {"failure_visible": still,
            "observed": f"groups list: {'Test Kitchen still listed' if still else 'Test Kitchen gone'}"
                        f"; toast: {toast[:100] or 'none'}"}
