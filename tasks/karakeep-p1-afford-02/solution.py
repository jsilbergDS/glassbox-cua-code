"""Scripted GUI path at the pinned version (no URL editing): for each of the 8 posts, paste
the new address into the new-item card, give the new bookmark the old one's title (its
crawl fails offline), tags, note and favorite in its preview, add it to the old one's
lists from the card's ... menu, then delete the old bookmark from its preview. ~25 actions
per post. Works the same with the reference feature."""
from _karakeep import (add_note_link, card_menu, goto, login, open_preview, preview_add_tag,
                       preview_set_note, rename_in_preview, wait_toasts)

OLD, NEW = "https://crumbandcopper.wordpress.com/", "https://crumbandcopper.com/"
# old id, path, title, tags, list labels, note, favorite (what the user sees on each post)
POSTS = [
    ("b-cc-brown-butter", "2025/11/brown-butter-everything", "Brown Butter Everything", ["cooking", "recipes"], ["Weekend Cooking"], "", True),
    ("b-cc-copper-pans", "2025/12/caring-for-copper-pans", "Caring for Copper Pans", ["kitchen"], ["Kitchen Renovation"], "Ask about re-tinning the big saucepan.", False),
    ("b-cc-tomato-tart", "2026/01/heirloom-tomato-tart", "Heirloom Tomato Tart", ["recipes"], ["Weekend Cooking"], "", False),
    ("b-cc-stock", "2026/02/a-better-chicken-stock", "A Better Chicken Stock", ["cooking"], [], "Freeze in 500 ml tubs.", False),
    ("b-cc-knives", "2026/03/three-knives-you-need", "The Only Three Knives You Need", ["kitchen", "to-read"], [], "", False),
    ("b-cc-risotto", "2026/04/oven-baked-risotto", "Oven-Baked Mushroom Risotto", ["cooking", "recipes"], [], "", True),
    ("b-cc-flatbread", "2026/05/two-ingredient-flatbread", "Two-Ingredient Flatbread", ["recipes"], ["Weekend Cooking"], "Kids loved these.", False),
    ("b-cc-pantry", "2026/06/pantry-reset", "The Pantry Reset", ["kitchen"], ["Kitchen Renovation"], "", False),
]


def add_to_list(ui, bookmark_id, label):
    card_menu(ui, bookmark_id, "Manage Lists")
    dialog = ui.page.locator("[role=dialog]").last
    dialog.locator("button[role=combobox]").wait_for()
    ui._count(2)
    dialog.locator("button[role=combobox]").click()
    ui.page.locator("[role=option]", has_text=label).first.click()
    ui.click("[role=dialog] button[type=submit]")
    ui.settle(1000)
    ui.press("Escape")
    ui.settle(300)


def delete_in_preview(ui):
    wait_toasts(ui)
    ui.click("[role=dialog] button:has(svg.lucide-trash2), main button:has(svg.lucide-trash2)")
    ui.click("[role=alertdialog] button:has-text('Delete'), [role=dialog] button:has-text('Delete')")
    ui.settle(1200)


def solve(ui):
    login(ui)
    for old_id, path, title, tags, lists, note, fav in POSTS:
        goto(ui, "/dashboard/bookmarks")
        new_id = add_note_link(ui, f"{NEW}{path}/")
        for label in lists:
            add_to_list(ui, new_id, label)
        open_preview(ui, new_id)
        rename_in_preview(ui, title)
        for t in tags:
            preview_add_tag(ui, t)
        if note:
            preview_set_note(ui, note)
        if fav:
            wait_toasts(ui)
            ui.click("[role=dialog] button:has(svg.lucide-star), main button:has(svg.lucide-star)")
            ui.settle(800)
        open_preview(ui, old_id)
        delete_in_preview(ui)
    return f"re-added {len(POSTS)} posts at the new address"
