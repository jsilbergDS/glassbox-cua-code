"""Scripted variant path with the reference feature: budgets page -> "Set available to
budgeted for several periods" -> 2024-01-01 .. 2024-12-31 -> Set available amounts."""


def solve(ui):
    ui.login()
    ui.goto("/budgets")
    ui.click("a.match_ab")
    ui.settle()
    ui.fill("input[name=start]", "2024-01-01")
    ui.fill("input[name=end]", "2024-12-31")
    ui.click("#match-budgeted button[type=submit]")
    ui.settle(800)
    return " ".join(" / ".join(ui.page.locator(".alert").all_inner_texts()).split())[:200]
