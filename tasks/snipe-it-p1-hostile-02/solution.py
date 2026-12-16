"""Scripted GUI path: look up HPL-0011 -> Checkin -> Checkin; then Checkout -> user Yuki
Tanaka -> Checkout. (No direct reassign at this version.)"""
from _snipe_it import flash, open_asset, select2


def solve(ui):
    ui.login()
    open_asset(ui, "HPL-0011")
    ui.click("a[href$='/checkin']:visible")
    ui.settle(1000)
    ui.click("#submit_button")
    ui.settle(1000)
    open_asset(ui, "HPL-0011")
    ui.click("a[href$='/checkout']:visible")
    ui.settle(1000)
    select2(ui, "assigned_user", "Tanaka", scope="body")  # the select sits outside the form element here
    ui.click("#submit_button")
    ui.settle(1000)
    return flash(ui)
