"""Scripted GUI path (no bulk edit): Table view; for each of the 18 open Billing To-Dos open
its dialog, type the due date one week later, add the tag, Save & Close."""

import datetime as dt

from _leantime import add_tag, open_ticket, us_date

FIRST_ID, OPEN, TAG, SHIFT = 18, 18, "billing-v2", 7


def solve(ui):
    ui.login()
    ui.switch_project("Payments Platform")
    ui.click("a:has-text('To-Dos')")
    ui.click("a:has-text('Table')")
    ui.settle()
    for i in range(OPEN):
        due = dt.date(2026, 11, 9) + dt.timedelta(days=(i * 3) % 37 + SHIFT)
        open_ticket(ui, FIRST_ID + i)
        ui.fill("input#deadline:visible", us_date(due))
        ui.press("Escape")
        add_tag(ui, TAG)
        ui.click("[name=saveAndCloseTicket][type=submit]:visible")
        ui.settle(2000)
    return f"{OPEN} To-Dos edited one by one"
