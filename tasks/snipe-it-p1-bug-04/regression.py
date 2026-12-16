"""Reference regression (fix quality): everything the reference fix repairs.

The fix lets end users accept any item type, not only license seats: Liam also has a pending
acceptance for a consumable (USB-C to HDMI Adapter), which hit the same checkouts() call.
Runs on the agent's patched app after the episode. Never shown to the agent. Self-contained
(the host imports this file for db_check).
"""


def gui(ui):
    ui.page.goto(ui.base + "/login")
    ui.fill("input[name=username]", "liam.oconnor")
    ui.fill("input[name=password]", "pineHollow6!")
    ui.press("Enter")
    ui.settle()
    ui.goto("/account/accept")
    ui.settle(1500)
    ui.click("tr:has-text('USB-C to HDMI Adapter') a[href*='/account/accept/']")
    ui.settle(1000)
    ui.click("input#accepted")
    ui.click("#submit-button")
    ui.settle(1500)


def db_check(db):
    rows = db.query("SELECT ca.accepted_at, ca.declined_at FROM checkout_acceptances ca "
                    "JOIN consumables c ON c.id = ca.checkoutable_id "
                    "WHERE ca.checkoutable_type = 'App\\\\Models\\\\Consumable' "
                    "AND c.name = 'USB-C to HDMI Adapter' AND ca.deleted_at IS NULL")
    ok = len(rows) == 1 and rows[0]["accepted_at"] and not rows[0]["declined_at"]
    return bool(ok), f"expected the adapter acceptance accepted, got {rows}"
