"""Scripted GUI path at the pinned version: on the Tags page, for every tag whose pill shows
a count of 1, hover the pill, click its x, confirm Delete (3 actions per tag, 91 tags).
Works the same with the reference feature."""
from _karakeep import login, tag_counts


def solve(ui):
    login(ui)
    ui.click("a[href='/dashboard/tags']")
    ui.page.wait_for_url("**/dashboard/tags", timeout=120_000)
    ui.page.locator("a[href^='/dashboard/tags/']").first.wait_for(timeout=120_000)
    ui.settle(800)
    targets = [tid for tid, (_, n) in tag_counts(ui).items() if n == 1]
    for tid in targets:
        pill = ui.page.locator(f"a[href='/dashboard/tags/{tid}']")
        ui._count(1)  # move the mouse onto the pill
        pill.hover()
        ui.click(f"div.group:has(> a[href='/dashboard/tags/{tid}']) button")
        ui.click("[role=dialog] button:has-text('Delete')")
        pill.wait_for(state="detached", timeout=30_000)
        ui.page.wait_for_timeout(200)
    return f"deleted {len(targets)} one-off tags"
