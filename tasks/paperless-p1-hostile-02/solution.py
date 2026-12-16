"""Scripted GUI path at v3.3.3 (no merge): for each duplicate correspondent, filter the
document list by it, select all, bulk-set the canonical correspondent, confirm; then delete
the duplicate on the Correspondents page and confirm."""
from _paperless import bulk_toggle, confirm, correspondent_id, login, select_all

MERGE = [("Stadtwerke Muenchen", "Stadtwerke München"), ("SWM", "Stadtwerke München"),
         ("Telekom Deutschland GmbH", "Deutsche Telekom"), ("Telekom", "Deutsche Telekom"),
         ("Allianz Versicherungs-AG", "Allianz")]


def solve(ui):
    login(ui)
    for dup, canon in MERGE:
        # filter the list by the duplicate (the Correspondent filter dropdown: 3 actions)
        ui.goto(f"/documents?correspondent__id__in={correspondent_id(ui, dup)}")
        ui.settle(800)
        select_all(ui)
        bulk_toggle(ui, "Correspondent", [canon])
    for dup, _ in MERGE:
        ui.goto("/correspondents")
        ui.page.wait_for_selector("#managementNameFilter", timeout=30_000)
        ui.fill("#managementNameFilter", dup)
        ui.page.wait_for_timeout(1200)
        row = f"tr.data-row:has(button:text-is('{dup}'))"
        ui.click(f"{row} button:visible:has-text('Delete')")
        confirm(ui)
    return "merged"
