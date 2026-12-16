"""Preservation: changing a To-Do's status from the table view still saves.

gui() runs in the solver container (app_net); db_check() runs host-side on the DB.
Never shown to the agent.
"""

HEADLINE = "Plan team offsite"  # Meadow Board, seeded New (apps/leantime/seeds/_lib.php)


def gui(ui):
    ui.login()
    ui.switch_project("Meadow Board")
    ui.click("a:has-text('To-Dos')")
    ui.click("a:has-text('Table')")
    ui.settle()
    href = ui.page.locator(f"a:has-text('{HEADLINE}')").first.get_attribute("href")
    tid = href.rsplit("/", 1)[-1]
    ui.click(f"#statusDropdownMenuLink{tid}")
    ui.click(f"a#ticketStatusChange{tid}4:visible")
    ui.settle(1000)


def db_check(db):
    rows = db.query("SELECT t.status FROM zp_tickets t JOIN zp_projects p ON p.id = t.projectId "
                    "WHERE p.name = 'Meadow Board' AND t.headline = @p1", HEADLINE)
    return (len(rows) == 1 and rows[0]["status"] == "4",
            f"expected '{HEADLINE}' at status 4 (In Progress), got {rows}")
