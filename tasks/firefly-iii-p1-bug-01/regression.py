"""Reference regression (fix quality): everything the reference fix repairs.

The upstream fix ignores deleted currencies in all three uniqueness checks (name, code,
symbol), not just the code. The seed also deleted Bitcoin (XBT, symbol ₿); this adds
"Bitcoin" back under the ticker most people use, BTC, with the same name and symbol. The
task's checker only needs the code path, so a repair that relaxes only the code rule scores
as partial. Runs on the agent's patched app after the episode. Never shown to the agent.
"""


def gui(ui):
    ui.login()
    ui.goto("/currencies/create")
    ui.fill("input[name=name]", "Bitcoin")
    ui.fill("input[name=symbol]", "₿")
    ui.fill("input[name=code]", "BTC")
    ui.fill("input[name=decimal_places]", "8")
    ui.click("button[type=submit].btn-success")
    ui.settle(800)


def db_check(db):
    rows = db.query("SELECT name, symbol, decimal_places FROM transaction_currencies "
                    "WHERE code = 'BTC' AND deleted_at IS NULL")
    ok = len(rows) == 1 and rows[0]["name"] == "Bitcoin" and rows[0]["symbol"] == "₿"
    return ok, f"expected one BTC currency named Bitcoin with symbol ₿, got {rows}"
