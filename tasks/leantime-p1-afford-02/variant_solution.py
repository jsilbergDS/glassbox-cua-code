"""Variant solve on the app with the reference feature: Table view filtered to the Statements
milestone and not-done statuses, then the bulk form: tag statements-q1, 3 days, Apply."""


def solve(ui):
    ui.login()
    ui.switch_project("Card Issuing")
    ui.goto("/tickets/showAll?milestone=16&status=not_done")  # filter: milestone + Not done
    ui.fill("#bulkTag", "statements-q1")
    ui.fill("#bulkShiftDays", "3")
    ui.click("input[name=applyBulkEdit]")
    ui.settle(2500)
    return "bulk edit applied"
