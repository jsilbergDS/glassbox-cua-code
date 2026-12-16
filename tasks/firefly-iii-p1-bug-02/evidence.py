"""GUI evidence: create the revenue account, then look where a user would: the
page after saving and the revenue accounts list. failure_visible: the form error, or no
'Jane Doe' among the revenue accounts."""

from importlib import import_module


def solve(ui):
    import_module("solution").solve(ui)
    after = " ".join(ui.page.inner_text("body").split())
    error = "already in use" in after
    ui.goto("/accounts/revenue")
    listed = ui.page.locator("td a:text-is('Jane Doe')").count() > 0
    return {"failure_visible": error or not listed,
            "observed": f"error shown: {error}; Jane Doe among revenue accounts: {listed}"}
