"""Reference regression (fix quality): everything the reference fix repairs, beyond the
checker. Renames a second Ideas column ("Parked" -> "On hold"), which at the pin is stored
under key 0 again, and renames a To-Do status column ("New" -> "Inbox"), whose integer keys
must keep working after the repair. Never shown to the agent."""

import re


def gui(ui):
    ui.login()
    ui.switch_project("Harbor Launch")
    ui.goto("/ideas/advancedBoards")
    ui.click("a.editHeadline[href*='label=deferred']")
    ui.settle(1500)
    ui.fill("input[name=newLabel]:visible", "On hold")
    ui.click("form.formModal input[type=submit]:visible")
    ui.settle(1500)
    ui.goto("/tickets/showKanban")
    ui.page.locator("a.editLabelModal[href*='module=ticketlabels'][href$='label=3']").first.evaluate("e => e.click()")
    ui.settle(1500)
    ui.fill("input[name=newLabel]:visible", "Inbox")
    ui.click("form.formModal input[type=submit]:visible")
    ui.settle(1500)


def db_check(db):
    ideas = db.query("SELECT value FROM zp_settings WHERE `key` = 'projectsettings.1.idealabels'")
    tickets = db.query("SELECT value FROM zp_settings WHERE `key` = 'projectsettings.1.ticketlabels'")
    iv = ideas[0]["value"] if ideas else ""
    tv = tickets[0]["value"] if tickets else ""
    ideas_ok = 's:8:"deferred";s:7:"On hold";' in iv and not re.search(r"(^|[;{])i:-?\d+;", iv)
    tickets_ok = bool(re.search(r'i:3;a:\d+:\{s:4:"name";s:5:"Inbox";', tv))
    return ideas_ok and tickets_ok, f"idealabels={iv[:300]!r} ticketlabels has Inbox: {tickets_ok}"
