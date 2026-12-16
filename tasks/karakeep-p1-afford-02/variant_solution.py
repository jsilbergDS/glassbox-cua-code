"""Variant solve on the app with the reference feature (3207264f): for each post, open its
preview, the action bar's Edit (pencil), replace the URL, Save (~9 actions each)."""
from _karakeep import login, open_preview

OLD, NEW = "https://hollowoakgarden.blogspot.com/", "https://hollowoak.garden/"
POSTS = {
    "b-ho-raised-beds": "2026/03/building-raised-beds.html",
    "b-ho-compost": "2026/04/hot-composting.html",
    "b-ho-tomatoes": "2026/05/tomato-cordons.html",
    "b-ho-wildflowers": "2026/06/wildflower-meadow.html",
}


def solve(ui):
    login(ui)
    for bid, path in POSTS.items():
        open_preview(ui, bid)
        scope = "[role=dialog]" if ui.page.locator("[role=dialog]").count() else "main"
        ui.click(f"{scope} button:has(svg.lucide-pencil)")
        url = ui.page.locator("[role=dialog] input[name=url]").last
        url.wait_for()
        ui._count(3)
        url.click()
        url.press("Control+A")
        url.type(NEW + path)
        ui.click("[role=dialog]:has(input[name=url]) button[type=submit]")
        ui.page.locator("[role=dialog] input[name=url]").wait_for(state="detached", timeout=30_000)
        ui.settle(800)
        ui.press("Escape")
    return f"updated {len(POSTS)} URLs"
