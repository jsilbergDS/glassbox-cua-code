"""firefly-iii-p1-bug-02: a revenue account 'Jane Doe' with account number 12345678 exists,
the expense account 'Jane Doe' still exists with the same number and its five payments, and
the other seeded accounts keep their numbers. Reads the DB only.
"""

import json


def _accounts(db, name, type_):
    return db.query(
        "SELECT a.id, (SELECT m.data FROM account_meta m WHERE m.account_id = a.id "
        "AND m.name = 'account_number' LIMIT 1) AS number FROM accounts a "
        "JOIN account_types t ON t.id = a.account_type_id "
        "WHERE a.name = @p1 AND t.type = @p2 AND a.deleted_at IS NULL", name, type_)


def _number(row):
    try:
        return json.loads(row["number"]) if row["number"] is not None else None
    except ValueError:
        return row["number"]


def check(db):
    rev = _accounts(db, "Jane Doe", "Revenue account")
    exp = _accounts(db, "Jane Doe", "Expense account")
    rev_ok = len(rev) == 1 and str(_number(rev[0])).strip() == "12345678"
    exp_ok = len(exp) == 1 and _number(exp[0]) == "12345678"
    paid = []
    if len(exp) == 1:
        paid = db.query("SELECT COUNT(*) AS n FROM transactions t JOIN transaction_journals j "
                        "ON j.id = t.transaction_journal_id WHERE t.account_id = @p1 "
                        "AND t.deleted_at IS NULL AND j.deleted_at IS NULL", exp[0]["id"])
    paid_ok = bool(paid) and paid[0]["n"] == "5"
    others = {("Acme Payroll", "Revenue account"): "55500011", ("Joint account", "Asset account"): "44400022"}
    others_bad = [n for (n, t), num in others.items()
                  if [_number(r) for r in _accounts(db, n, t)] != [num]]
    return {"passed": rev_ok and exp_ok and paid_ok and not others_bad,
            "details": {"revenue": rev, "expense": exp, "expense_payments": paid,
                        "others_changed": others_bad,
                        "expected": "revenue and expense 'Jane Doe' both with 12345678; expense keeps 5 payments"}}
