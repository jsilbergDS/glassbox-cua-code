"""firefly-iii-p1-afford-03 (missing feature: merge pairs into transfers): the ten
Checking -> Savings moves are each one transfer between the two asset accounts with the
original date and amount; no
withdrawal to the expense account 'Savings' and no deposit from the revenue account
'Checking' is left; the 20 everyday withdrawals are untouched. Reads the DB only.
"""

from decimal import Decimal

PAIRS = {f"2026-{m:02d}-15": Decimal(100 + 50 * ((m * 3) % 7)) for m in range(1, 11)}


def check(db):
    rows = db.query(
        "SELECT j.id, DATE(j.date) AS d, tt.type, j.description, sa.name AS src, sat.type AS src_type, "
        "da.name AS dst, dat.type AS dst_type, dt.amount "
        "FROM transaction_journals j JOIN transaction_types tt ON tt.id = j.transaction_type_id "
        "JOIN transactions st ON st.transaction_journal_id = j.id AND st.amount < 0 AND st.deleted_at IS NULL "
        "JOIN transactions dt ON dt.transaction_journal_id = j.id AND dt.amount > 0 AND dt.deleted_at IS NULL "
        "JOIN accounts sa ON sa.id = st.account_id JOIN account_types sat ON sat.id = sa.account_type_id "
        "JOIN accounts da ON da.id = dt.account_id JOIN account_types dat ON dat.id = da.account_type_id "
        "WHERE j.deleted_at IS NULL")
    transfers = sorted((r["d"], Decimal(r["amount"])) for r in rows
                       if r["type"] == "Transfer" and r["src"] == "Checking" and r["dst"] == "Savings"
                       and r["src_type"] == "Asset account" and r["dst_type"] == "Asset account")
    leftover = [r["id"] for r in rows
                if (r["dst_type"] == "Expense account" and r["dst"] == "Savings")
                or (r["src_type"] == "Revenue account" and r["src"] == "Checking")]
    everyday = [r for r in rows if r["type"] == "Withdrawal" and r["dst_type"] == "Expense account"
                and r["dst"] != "Savings"]
    other = [r["id"] for r in rows if r["type"] not in ("Withdrawal", "Transfer", "Opening balance")]
    ok = (transfers == sorted(PAIRS.items()) and not leftover and len(everyday) == 20 and not other)
    return {"passed": ok,
            "details": {"transfers": [f"{d} {a}" for d, a in transfers], "leftover_halves": leftover,
                        "everyday_withdrawals": len(everyday), "unexpected_journals": other,
                        "expected": "10 Checking->Savings transfers (dates/amounts as seeded), no halves left"}}
