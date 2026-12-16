"""Preservation: creating a location through the GUI still saves it.

A location is the simplest write that goes through the shared form layout, CSRF and the
ImageUploadRequest path most Snipe-IT edit forms use. gui() runs in the solver container;
db_check() host-side. Never shown to the agent.
"""

NAME = "Preservation Check Site"


def gui(ui):
    ui.login()
    ui.goto("/locations/create")
    ui.fill("input[name=name]", NAME)
    ui.click("#create-form button[type=submit]")
    ui.settle(1000)


def db_check(db):
    rows = db.query("SELECT id FROM locations WHERE name = @p1 AND deleted_at IS NULL", NAME)
    return (len(rows) == 1, f"expected location '{NAME}', got {rows}")
