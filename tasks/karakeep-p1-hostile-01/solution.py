"""Scripted GUI path at the pinned version: for each bookmark, open its preview (the card's
expand icon), click the pencil beside the title, replace the text, click the check. With
the reference improvement (3207264f) the same preview path still works."""
from _karakeep import login, open_preview, rename_in_preview

RENAMES = {
    "b-shakshuka": "Shakshuka",
    "b-pasteis": "Pastéis de nata",
    "b-lisbon-guide": "Lisbon neighbourhoods",
    "b-sintra": "Pena Palace",
    "b-ts-handbook": "TS narrowing",
    "b-css-grid": "CSS Grid guide",
    "b-cabinets": "Painting cabinets",
    "b-index-funds": "Three-fund portfolio",
}


def solve(ui):
    login(ui)
    for bid, title in RENAMES.items():
        open_preview(ui, bid)
        rename_in_preview(ui, title)
        ui.press("Escape")
        ui.settle(300)
    return f"renamed {len(RENAMES)} bookmarks"
