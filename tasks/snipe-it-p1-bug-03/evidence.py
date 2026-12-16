"""GUI evidence: save the 1.234,56 format, then open HPL-0005 and read its purchase cost."""


def solve(ui):
    ui.login()
    ui.goto("/admin/localization")
    ui.settle(1000)
    ui.select("select[name=digit_separator]", label="1.234,56")
    ui.click("form[action$='/admin/localization']:not(#deleteForm):not(#restoreForm) button[type=submit]")
    ui.settle(1000)
    ui.fill("input#tagSearch", "HPL-0005")
    ui.press("Enter")
    ui.settle()
    lines = [t.strip() for t in ui.page.locator("body").inner_text().split("\n") if "289" in t]
    us = any("1,289.00" in t for t in lines)
    de = any("1.289,00" in t for t in lines)
    return {"failure_visible": us and not de, "observed": f"HPL-0005 cost shown as {lines[:2]}"}
