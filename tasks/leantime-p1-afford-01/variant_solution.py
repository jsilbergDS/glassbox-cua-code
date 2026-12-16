"""Variant solve on the app with the reference feature: Kanban -> each original's "..." menu
-> Duplicate To-Do -> new title -> Duplicate."""

from _leantime import card_menu

SOURCES = ["SSO login", "Invoice export", "Audit log"]


def solve(ui):
    ui.login()
    ui.switch_project("Web Portal")
    ui.click("a:has-text('To-Dos')")
    ui.settle()
    for title in SOURCES:
        card_menu(ui, title, "a.duplicateTicketLink")
        ui.fill("#duplicateHeadline:visible", f"Review: {title}")
        ui.click("input[name=duplicate]:visible")
        ui.settle(2500)
    return "3 duplicates"
