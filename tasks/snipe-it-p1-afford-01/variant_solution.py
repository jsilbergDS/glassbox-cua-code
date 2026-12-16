"""Scripted variant path with the reference feature: Users -> Maria Gonzalez -> Transfer
items -> Transfer to Sofia Reyes (everything is preselected) -> reason -> Save."""
from _snipe_it import flash, select2


def solve(ui):
    ui.login()
    ui.goto("/users")
    ui.settle(1500)
    ui.click("a:text-is('Maria Gonzalez')")
    ui.settle(1500)
    ui.click("a[href$='/transfer']:visible")
    ui.settle(1000)
    select2(ui, "target_user_id", "Reyes", scope="form[action$='/transfer']")
    ui.fill("textarea#note", "Maria is leaving; Sofia takes over her accounts.")
    ui.click("#submit_button")
    ui.settle(1500)
    return flash(ui)
