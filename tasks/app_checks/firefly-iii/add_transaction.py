"""Preservation: creating a category through the GUI still saves it.

(Despite the file name, it creates a category: the simplest write that touches the shared
form, CSRF and repository code.) gui() runs in the solver container; db_check() host-side.
Never shown to the agent.
"""

NAME = "Preservation check category"


def gui(ui):
    ui.login()
    ui.goto("/categories/create")
    ui.fill("input[name=name]", NAME)
    ui.click("button[type=submit].btn-success")
    ui.settle(1000)


def db_check(db):
    rows = db.query("SELECT id FROM categories WHERE name = @p1 AND deleted_at IS NULL", NAME)
    return (len(rows) == 1, f"expected category '{NAME}', got {rows}")
