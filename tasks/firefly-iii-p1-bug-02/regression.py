"""Reference regression (fix quality): everything the reference fix repairs, and
what it keeps. Upstream lets an expense and a revenue account share a number in either
direction, while other accounts still may not. This creates an expense account with the
number of the revenue account 'Acme Payroll' (must save), then an asset account with the
number of the asset 'Joint account' (must still be refused). A repair that drops the
uniqueness check altogether, or only handles revenue-after-expense, scores as partial.
Never shown to the agent.
"""


def _create(ui, kind, name, number):
    ui.goto(f"/accounts/create/{kind}")
    ui.fill("input[name=name]", name)
    ui.fill("input[name=account_number]", number)
    ui.click("button[type=submit].btn-success")
    ui.settle(800)


def gui(ui):
    ui.login()
    _create(ui, "expense", "Acme Payroll", "55500011")
    _create(ui, "asset", "Joint account (old card)", "44400022")


def db_check(db):
    exp = db.query("SELECT a.id FROM accounts a JOIN account_types t ON t.id = a.account_type_id "
                   "JOIN account_meta m ON m.account_id = a.id AND m.name = 'account_number' "
                   "WHERE a.name = 'Acme Payroll' AND t.type = 'Expense account' AND a.deleted_at IS NULL "
                   "AND m.data = '\"55500011\"'")
    dup = db.query("SELECT id FROM accounts WHERE name = 'Joint account (old card)' AND deleted_at IS NULL")
    ok = len(exp) == 1 and not dup
    return ok, f"expected the expense 'Acme Payroll' with 55500011 and no second asset with 44400022; got {exp} / {dup}"
