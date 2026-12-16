"""Scripted GUI path: Admin settings -> Localization -> number format 1.234,56 -> Save."""
from _snipe_it import flash


def solve(ui):
    ui.login()
    ui.goto("/admin/localization")
    ui.settle(1000)
    ui.select("select[name=digit_separator]", label="1.234,56")
    ui.click("form[action$='/admin/localization']:not(#deleteForm):not(#restoreForm) button[type=submit]")
    ui.settle(1000)
    return flash(ui)
