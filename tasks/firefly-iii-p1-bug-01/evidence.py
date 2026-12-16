"""GUI evidence: add GBP through the form, then look where a user would: the
page after saving and the currency list. failure_visible: a validation error, or no British
pound in the list."""

from importlib import import_module


def solve(ui):
    import_module("solution").solve(ui)
    after = " ".join(ui.page.inner_text("body").split())
    error = "already been taken" in after
    ui.goto("/currencies")
    listed = ui.page.locator("td:has-text('British pound')").count() > 0
    return {"failure_visible": error or not listed,
            "observed": f"error shown: {error}; British pound listed: {listed}; {after[:120]!r}"}
