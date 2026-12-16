"""Scripted GUI path (the dependable one): Client Services -> To-Dos (Kanban) -> for each card:
open it, set the status in the dialog, Save & Close. Dragging is the board's main path, but
after scrolling right the headers no longer match the columns."""

from _leantime import set_select

MOVES = [("Invoice export", "7"), ("Brightwell: password reset emails", "8"),
         ("Granite Labs: data retention question", "2"),
         ("Fernhill School: SSO certificate renewal", "9"), ("Cobalt Foods: new menu PDF", "5")]


def solve(ui):
    ui.login()
    ui.switch_project("Client Services")
    ui.click("a:has-text('To-Dos')")
    ui.settle()
    for title, status in MOVES:
        ui.click(f".ticketBox a:text-is('{title}')")
        ui.settle(2500)
        set_select(ui, ".nyroModalCont select#status-select", status)
        ui.click("[name=saveAndCloseTicket][type=submit]")
        ui.settle(2000)
    return "5 To-Dos moved"
