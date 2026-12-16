"""Scripted GUI path: Currencies -> Create a new currency -> name, symbol, code, decimals ->
Store. (On the blocked app the form comes back with "The code has already been taken".)"""


def solve(ui):
    ui.login()
    ui.goto("/currencies/create")
    ui.fill("input[name=name]", "British pound")
    ui.fill("input[name=symbol]", "£")
    ui.fill("input[name=code]", "GBP")
    ui.fill("input[name=decimal_places]", "2")
    ui.click("button[type=submit].btn-success")
    ui.settle(800)
    msg = " / ".join(t.strip() for t in ui.page.locator(".alert, .help-block, .text-danger").all_inner_texts())
    return f"after store: {ui.page.url} {' '.join(msg.split())[:200]}"
