"""firefly-iii-p1-afford-01: for each month of 2025 there is exactly one USD "available to
budget" row covering that month whose amount equals the sum of that month's budget limits;
the budget limits are unchanged, and the 2026 available amounts are untouched. Reads the DB only.
"""

from decimal import Decimal

YEAR = 2025
LIMITS = 110  # 5 budgets x (12 months of 2025 + 10 of 2026)
OTHER_AB = {"2026-01-01": Decimal("2600"), "2026-02-01": Decimal("2600")}


def check(db):
    limits = db.query("SELECT DATE_FORMAT(bl.start_date, '%Y-%m') AS ym, SUM(bl.amount) AS total, "
                      "COUNT(*) AS n FROM budget_limits bl JOIN budgets b ON b.id = bl.budget_id "
                      "WHERE b.deleted_at IS NULL GROUP BY 1")
    budgeted = {r["ym"]: Decimal(r["total"]) for r in limits}
    n_limits = sum(int(r["n"]) for r in limits)
    abs_ = db.query("SELECT DATE(a.start_date) AS s, DATE(a.end_date) AS e, a.amount "
                    "FROM available_budgets a JOIN transaction_currencies c ON c.id = a.transaction_currency_id "
                    "WHERE c.code = 'USD' AND a.deleted_at IS NULL")
    wrong = []
    for m in range(1, 13):
        ym = f"{YEAR}-{m:02d}"
        rows = [r for r in abs_ if r["s"].startswith(ym) or r["e"].startswith(ym)]
        if (len(rows) != 1 or rows[0]["s"] != f"{ym}-01" or not rows[0]["e"].startswith(ym)
                or Decimal(rows[0]["amount"]) != budgeted.get(ym)):
            wrong.append({"month": ym, "rows": rows, "budgeted": str(budgeted.get(ym))})
    others = {r["s"]: Decimal(r["amount"]) for r in abs_
              if not (r["s"].startswith(str(YEAR)) or r["e"].startswith(str(YEAR)))}
    return {"passed": not wrong and n_limits == LIMITS and others == OTHER_AB,
            "details": {"wrong_months": wrong[:6], "n_wrong": len(wrong), "budget_limits": n_limits,
                        "other_available": {k: str(v) for k, v in others.items()},
                        "expected": f"each {YEAR} month: one available amount = total budgeted"}}
