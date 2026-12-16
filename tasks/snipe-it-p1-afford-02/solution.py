"""Scripted GUI path without bulk check-in: Quick Scan Checkin, one tag at a time (the
shortest route at this version; the check-in form per asset takes more). The loaners'
tags, HPL-0014..HPL-0067, are read off the assets list (reading is free)."""


def solve(ui):
    ui.login()
    ui.goto("/hardware/quickscancheckin")
    ui.settle(1000)
    for n in range(14, 68):
        ui.fill("input#asset_tag", f"HPL-{n:04d}")
        ui.press("Enter")
        ui.page.wait_for_timeout(700)  # the check-in posts in the background
    ui.settle(1500)
    return "54 tags scanned"
