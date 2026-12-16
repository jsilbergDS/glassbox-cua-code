"""Scripted GUI path (the hidden way): Preferences -> Layout -> list page size 50 -> Save,
then on the asset accounts page drag each account into place, top to bottom (selection sort:
one drag per account that is out of place)."""

NAMES = sorted(["Checking", "Wallet", "Pension", "Emergency fund", "Tax reserve", "Brokerage",
                "Holiday fund", "Kids savings", "Car fund", "Savings", "Gift fund", "House deposit",
                "Joint account", "Bike fund"], key=str.lower)


def _names(ui):
    return [n.strip() for n in ui.page.locator("#sortable-table tbody tr.sortable-object td:nth-child(2) a").all_inner_texts()]


def _drag_row(ui, src_idx, dst_idx):
    """Drag row src_idx's handle above row dst_idx (one agent drag), with intermediate moves so
    jQuery UI's sortable sees a real drag."""
    rows = ui.page.locator("#sortable-table tbody tr.sortable-object")
    h = rows.nth(src_idx).locator(".object-handle").bounding_box()
    t = rows.nth(dst_idx).bounding_box()
    x, y = h["x"] + h["width"] / 2, h["y"] + h["height"] / 2
    ty = t["y"] + 3
    ui._count(1)
    m = ui.page.mouse
    m.move(x, y)
    m.down()
    m.move(x, y - 5, steps=3)
    m.move(x, ty, steps=15)
    m.move(x, ty - 2, steps=2)
    m.up()
    ui.page.wait_for_load_state("networkidle")
    ui.page.wait_for_timeout(400)


def solve(ui):
    ui.login()
    ui.goto("/preferences")
    ui.click("a[href='#layout']")
    ui.fill("input[name=listPageSize]", "50")
    ui.click("button[type=submit].btn-success.btn-lg")
    ui.settle()
    ui.goto("/accounts/asset")
    for i, want in enumerate(NAMES):
        names = _names(ui)
        if names[i] != want:
            _drag_row(ui, names.index(want), i)
    ui.goto("/accounts/asset")
    return f"order shown: {_names(ui)}"
