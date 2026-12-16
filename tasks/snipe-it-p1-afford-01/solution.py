"""Scripted GUI path without a transfer feature: from Ravi's user page, each asset is checked
in and checked out to Daniel, each license seat is checked in and a seat of the same license
checked out to Daniel, each accessory is checked in from Ravi and checked out to Daniel
(18 items, 2 forms each). Opening a form by URL counts as an address-bar navigation (3)."""
import re

from _snipe_it import select2

FROM_NAME, TO_SEARCH = "Ravi Patel", "Okafor"


def handover_one_by_one(ui, from_name, to_search):
    ui.login()
    ui.goto("/users")
    ui.settle(1500)
    ui.click(f"a:text-is('{from_name}')")
    ui.settle(1500)
    hrefs = ui.page.locator("a[href]").evaluate_all(
        "els => els.map(e => [e.getAttribute('href'), e.innerText.trim()])")
    paths = [re.sub(r"^https?://[^/]+", "", h) for h, _ in hrefs]
    assets = sorted({m.group(1) for p in paths if (m := re.fullmatch(r"/hardware/(\d+)/checkin", p))}, key=int)
    seats = sorted({m.group(1) for p in paths if (m := re.fullmatch(r"/licenses/(\d+)/checkin", p))}, key=int)
    acc_checkouts = sorted({m.group(1) for p in paths
                            if (m := re.fullmatch(r"/accessories/(\d+)/checkin/user", p))}, key=int)
    # The license / accessory each row belongs to (its name links to the item's page).
    licenses = [m.group(1) for p in paths if (m := re.fullmatch(r"/licenses/(\d+)", p))]
    accessories = [m.group(1) for p in paths if (m := re.fullmatch(r"/accessories/(\d+)", p))]
    for aid in assets:
        ui.goto(f"/hardware/{aid}/checkin")
        ui.click("#submit_button")
        ui.settle(500)
        ui.goto(f"/hardware/{aid}/checkout")
        select2(ui, "assigned_user", to_search, scope=f"form[action$='/hardware/{aid}/checkout']")
        ui.click("#submit_button")
        ui.settle(500)
    for sid, lid in zip(seats, licenses):
        ui.goto(f"/licenses/{sid}/checkin")
        ui.click("#submit_button")
        ui.settle(500)
        ui.goto(f"/licenses/{lid}/checkout")
        select2(ui, "assigned_to", to_search, scope=f"form[action$='/licenses/{lid}/checkout']")
        ui.click("#submit_button")
        ui.settle(500)
    for cid, accid in zip(acc_checkouts, accessories):
        ui.goto(f"/accessories/{cid}/checkin/user")
        ui.click("#submit_button")
        ui.settle(500)
        ui.goto(f"/accessories/{accid}/checkout")
        select2(ui, "assigned_user", to_search, scope=f"form[action$='/accessories/{accid}/checkout']")
        ui.click("#submit_button")
        ui.settle(500)
    return f"{len(assets)} assets, {len(seats)} seats, {len(acc_checkouts)} accessories moved"


def solve(ui):
    return handover_one_by_one(ui, FROM_NAME, TO_SEARCH)
