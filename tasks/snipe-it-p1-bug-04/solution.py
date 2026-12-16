"""Scripted GUI path (as Liam): Accept assets -> Tableau Creator -> I accept -> submit."""
from _snipe_it import flash, login_as


def accept_tableau(ui):
    login_as(ui, "liam.oconnor")
    ui.goto("/account/accept")
    ui.settle(1500)
    ui.click("tr:has-text('Tableau Creator') a[href*='/account/accept/']")
    ui.settle(1000)
    ui.click("input#accepted")
    ui.click("#submit-button")
    ui.settle(1500)


def solve(ui):
    accept_tableau(ui)
    return flash(ui) or ui.page.title()
