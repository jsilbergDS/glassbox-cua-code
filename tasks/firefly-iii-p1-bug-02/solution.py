"""Scripted GUI path: Accounts -> Revenue accounts -> Create -> name 'Jane Doe', account
number 12345678 -> Store. (On the blocked app: "this account number is already in use".)"""


def solve(ui):
    ui.login()
    ui.goto("/accounts/create/revenue")
    ui.fill("input[name=name]", "Jane Doe")
    ui.fill("input[name=account_number]", "12345678")
    ui.click("button[type=submit].btn-success")
    ui.settle(800)
    msg = " / ".join(ui.page.locator(".alert, .help-block, .text-danger").all_inner_texts())
    return f"after store: {ui.page.url} {' '.join(msg.split())[:200]}"
