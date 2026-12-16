"""firefly-iii-p1-hostile-01: every supermarket withdrawal (Kroger, Safeway, Trader Joe's)
dated January-March 2026 has the category Groceries; the April-June ones and all other
transactions still have no category. Reads the DB only.
"""

STORES = ("Kroger", "Safeway", "Trader Joe's")


def check(db):
    rows = db.query(
        "SELECT j.id, DATE(j.date) AS d, da.name AS dst, "
        "(SELECT GROUP_CONCAT(c.name) FROM category_transaction_journal cj JOIN categories c "
        " ON c.id = cj.category_id WHERE cj.transaction_journal_id = j.id) AS cat "
        "FROM transaction_journals j JOIN transaction_types tt ON tt.id = j.transaction_type_id "
        "JOIN transactions dt ON dt.transaction_journal_id = j.id AND dt.amount > 0 AND dt.deleted_at IS NULL "
        "JOIN accounts da ON da.id = dt.account_id WHERE j.deleted_at IS NULL AND tt.type = 'Withdrawal'")
    q1 = [r for r in rows if r["dst"] in STORES and r["d"] < "2026-04-01"]
    later = [r for r in rows if r["dst"] in STORES and r["d"] >= "2026-04-01"]
    others = [r for r in rows if r["dst"] not in STORES]
    q1_bad = [r["id"] for r in q1 if r["cat"] != "Groceries"]
    later_bad = [r["id"] for r in later if r["cat"] is not None]
    others_bad = [r["id"] for r in others if r["cat"] is not None]
    ok = len(q1) == 12 and len(later) == 12 and len(others) == 12 and not (q1_bad or later_bad or others_bad)
    return {"passed": ok, "details": {"q1": len(q1), "q1_not_groceries": q1_bad,
                                      "after_march_categorised": later_bad, "others_categorised": others_bad,
                                      "expected": "12 Q1 supermarket runs in Groceries, 12 later and 12 others untouched"}}
