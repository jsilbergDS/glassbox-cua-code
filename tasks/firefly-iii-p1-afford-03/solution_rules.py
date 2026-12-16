"""Alternative scripted GUI path (existing features only; not the measured path, see
firefly-iii-p1-afford-03.py): a rule converting the "to Savings" halves
into transfers to the Savings asset account, a rule deleting the "from Checking" halves,
each applied to existing transactions (default range: first transaction .. today)."""

from _firefly_p1 import apply_rule, create_rule


def solve(ui):
    ui.login()
    convert = create_rule(ui, "Savings moves: make transfers", "description_is",
                          "Online transfer to Savings", "convert_transfer", "Savings")
    out = [apply_rule(ui, convert)]
    delete = create_rule(ui, "Savings moves: drop duplicate income", "description_is",
                         "Online transfer from Checking", "delete_transaction", None)
    out.append(apply_rule(ui, delete))
    return " | ".join(" ".join(o.split())[:120] for o in out)
