"""firefly-iii-p1-hostile-02: the 14 asset accounts, sorted by their stored order, are in
alphabetical order by name, with distinct orders; none renamed, deleted or added. Reads the
DB only.
"""

NAMES = sorted(["Checking", "Wallet", "Pension", "Emergency fund", "Tax reserve", "Brokerage",
                "Holiday fund", "Kids savings", "Car fund", "Savings", "Gift fund", "House deposit",
                "Joint account", "Bike fund"], key=str.lower)


def check(db):
    rows = db.query("SELECT a.name, a.`order` AS o FROM accounts a JOIN account_types t "
                    "ON t.id = a.account_type_id WHERE t.type = 'Asset account' AND a.deleted_at IS NULL")
    by_order = [r["name"] for r in sorted(rows, key=lambda r: int(r["o"]))]
    distinct = len({r["o"] for r in rows}) == len(rows)
    ok = sorted(by_order, key=str.lower) == NAMES and by_order == NAMES and distinct
    return {"passed": ok, "details": {"order_now": by_order, "orders_distinct": distinct,
                                      "expected": NAMES}}
