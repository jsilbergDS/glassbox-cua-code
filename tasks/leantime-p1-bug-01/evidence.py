"""GUI evidence: rename the column, then reload the Ideas board the way a user would.
failure_visible: the board doesn't load, or no column is called "Pilot"."""


def solve(ui):
    ui.login()
    ui.switch_project("Harbor Launch")
    ui.goto("/ideas/advancedBoards")
    ui.click("a.editHeadline[href*='label=validation']")
    ui.settle(1500)
    ui.fill("input[name=newLabel]:visible", "Pilot")
    ui.click("form.formModal input[type=submit]:visible")
    ui.settle(1500)
    ui._count(1)  # reload
    resp = ui.page.goto(ui.base + "/ideas/advancedBoards")
    ui.settle()
    heads = [h.strip() for h in ui.page.locator("#sortableIdeaKanban h4.widgettitle").all_inner_texts()]
    failed = resp.status >= 400 or "Pilot" not in heads
    return {"failure_visible": failed,
            "observed": f"board reload HTTP {resp.status}, column headers {heads}"}
