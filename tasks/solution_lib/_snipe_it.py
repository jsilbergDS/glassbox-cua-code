"""Shared GUI helpers for the Snipe-IT task scripts (tasks/snipe-it-p1-*/*.py).

Every helper counts its actions through the UI object (tasks/gui_runner/runner.py).
"""

PASSWORD_USERS = "pineHollow6!"  # seeded non-admin users (apps/snipe-it/seed.php)


def login_as(ui, username, password=PASSWORD_USERS):
    """Sign in as a seeded user (ui.login() signs in as tess.holm)."""
    ui.page.goto(ui.base + "/login")
    ui.fill("input[name=username]", username)
    ui.fill("input[name=password]", password)
    ui.press("Enter")
    ui.settle()


def open_asset(ui, tag):
    """The top bar's asset-tag lookup: type the tag, Enter (lands on the asset page)."""
    ui.fill("input#tagSearch", tag)
    ui.press("Enter")
    ui.settle()


def select2(ui, select_name, text, scope="form#create-form"):
    """Pick an option in a select2 (ajax) dropdown: open, type, choose."""
    ui.click(f"{scope} select[name='{select_name}'] + .select2 .select2-selection")
    ui._count(2)
    ui.page.keyboard.type(text)
    ui.page.wait_for_selector(".select2-results__option:not(.loading-results)")
    ui.settle(800)
    ui.click(f".select2-results__option:has-text('{text}')")
    ui.settle(300)


def save(ui, scope="form#create-form"):
    ui.click(f"{scope} button[type=submit]")
    ui.settle(800)


def flash(ui):
    """Text of the success / error flash on the current page."""
    loc = ui.page.locator(".alert-success:visible, .alert-danger:visible, .alert-warning:visible")
    return " ".join(" ".join(loc.all_inner_texts()).split())[:200]
