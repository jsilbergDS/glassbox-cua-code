"""Scripted variant path with the reference feature: Custom Fields -> the fieldset's Clone
button -> name -> submit."""
from _snipe_it import flash

SOURCE, COPY = "Network Switch Profile", "Network Switch Profile - Branch"


def solve(ui):
    ui.login()
    ui.goto("/fields")
    ui.settle(1500)
    ui.click(f"tr:has(a:text-is('{SOURCE}')) a[data-target^='#cloneFieldsetModal']")
    ui.settle(800)
    ui.fill(".modal.in input:visible, .modal.show input:visible", COPY)
    ui.click(".modal.in button[type=submit]:visible, .modal.show button[type=submit]:visible")
    ui.settle(2000)
    return flash(ui)
