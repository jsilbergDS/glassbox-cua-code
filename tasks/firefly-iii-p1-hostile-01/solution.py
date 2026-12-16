"""Scripted GUI path: Rules -> the rule's "apply" -> start 2026-01-01, end 2026-03-31 ->
Execute -> accept the native confirm() popup."""

from _firefly_p1 import apply_rule


def solve(ui):
    ui.login()
    ui.goto("/rules")
    rule = ui.page.locator("a[href*='/rules/select/']").first.get_attribute("href").rsplit("/", 1)[-1]
    msg = apply_rule(ui, rule, "2026-01-01", "2026-03-31")
    return f"rule {rule} applied: {' '.join(msg.split())[:200]}"
