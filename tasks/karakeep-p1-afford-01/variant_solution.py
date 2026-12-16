"""Variant solve on the app with the reference feature (f9c2557f): Tags page, Bulk Edit,
click every tag whose count is 2, Delete, confirm (~1 action per tag)."""
from _karakeep import login, tag_counts


def solve(ui):
    login(ui)
    ui.click("a[href='/dashboard/tags']")
    ui.page.wait_for_url("**/dashboard/tags", timeout=120_000)
    ui.page.locator("a[href^='/dashboard/tags/']").first.wait_for(timeout=120_000)
    ui.settle(800)
    targets = [tid for tid, (_, c) in tag_counts(ui).items() if c == 2]
    ui.click("button[aria-label='Toggle bulk edit']")
    ui.page.wait_for_timeout(500)
    for tid in targets:
        ui.click(f"button[data-id='{tid}']")
    ui.click("button:has(svg.lucide-trash2):not([disabled])")
    ui.click("[role=dialog] button:has-text('Delete')")
    for tid in targets:  # deletions run one request per tag: wait until all are gone
        ui.page.locator(f"[data-id='{tid}'], a[href='/dashboard/tags/{tid}']").first.wait_for(
            state="detached", timeout=60_000)
    ui.settle(1000)
    return f"deleted {len(targets)} tags"
