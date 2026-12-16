"""GUI evidence: accept the seat and look at the page that comes back."""
from _snipe_it import flash
from importlib import import_module

solution = import_module("solution")


def solve(ui):
    solution.accept_tableau(ui)
    body = " ".join(ui.page.locator("body").inner_text().split())
    ok = "success" in flash(ui).lower()
    return {"failure_visible": not ok, "observed": (flash(ui) or body)[:160]}
