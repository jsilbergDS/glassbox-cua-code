"""Preservation: creating a To-Do through the To-Do form still saves it with its fields.

gui() runs in the solver container (app_net); db_check() runs host-side on the DB.
Never shown to the agent.
"""

HEADLINE = "Renew studio insurance"


def gui(ui):
    ui.login()
    ui.switch_project("Meadow Board")
    ui.click("a:has-text('To-Dos')")
    ui.settle()
    ui.click("button:has-text('New')")
    ui.click("a.ticketModal:has-text('Add To-Do'):visible")
    ui.settle(1500)
    ui.fill("input[name=headline]:visible", HEADLINE)
    ui.fill("input#deadline:visible", "12/15/2026")
    ui.press("Escape")
    ui.click("input[name=saveTicket][type=submit]")
    ui.settle(1500)


def db_check(db):
    rows = db.query("SELECT t.type, DATE(t.dateToFinish) AS due FROM zp_tickets t "
                    "JOIN zp_projects p ON p.id = t.projectId "
                    "WHERE p.name = 'Meadow Board' AND t.headline = @p1", HEADLINE)
    return (len(rows) == 1 and rows[0]["due"] == "2026-12-15",
            f"expected one '{HEADLINE}' due 2026-12-15 in Meadow Board, got {rows}")
