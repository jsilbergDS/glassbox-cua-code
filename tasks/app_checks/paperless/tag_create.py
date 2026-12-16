"""Preservation: creating a tag through the GUI (Tags page -> Create -> name -> Save)
still saves it. gui() runs in the solver container; db_check() host-side. Never shown to
the agent."""
NAME = "Preservation check tag"


def gui(ui):
    from _paperless import login  # solver container only (the runner puts solution_lib/ on sys.path)
    login(ui)
    ui.goto("/tags")
    ui.click("button:has-text('Create')")
    ui.fill("ngb-modal-window pngx-input-text[formcontrolname=name] input", NAME)
    ui.click("ngb-modal-window button:has-text('Save')")
    ui.settle(1500)


def db_check(db):
    rows = db.query("SELECT id FROM documents_tag WHERE name = :'p1'", NAME)
    return (len(rows) == 1, f"expected tag '{NAME}', got {rows}")
