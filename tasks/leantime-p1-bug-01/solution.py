"""Scripted GUI path: Harbor Launch -> Ideas (Kanban view) -> edit icon on the "In Review"
column -> new label "Pilot" -> Save."""


def rename_idea_column(ui, key, name):
    ui.goto("/ideas/advancedBoards")
    ui.click(f"a.editHeadline[href*='label={key}']")
    ui.settle(1500)
    ui.fill("input[name=newLabel]:visible", name)
    ui.click("form.formModal input[type=submit]:visible")
    ui.settle(1500)


def solve(ui):
    ui.login()
    ui.switch_project("Harbor Launch")
    rename_idea_column(ui, "validation", "Pilot")
    return "renamed In Review to Pilot"
