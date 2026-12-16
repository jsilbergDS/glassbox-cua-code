"""firefly-iii-p1-afford-03 (variant): the eight Checking -> Holiday Fund standing orders
are each one transfer between the two asset accounts with the original date and amount; no
withdrawal to the expense account 'Holiday Fund' and no deposit from the revenue account
'Checking' is left; the 16 everyday withdrawals and the two interest deposits are untouched.
Reads the DB only.
"""

from decimal import Decimal

MOVES = {f"2026-{m:02d}-01": Decimal(75 + 25 * ((m * 5) % 6)) for m in range(2, 10)}
INTEREST = [("2026-06-30", Decimal("3.12")), ("2026-09-30", Decimal("3.47"))]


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
                       if r["type"] == "Transfer" and r["src"] == "Checking" and r["dst"] == "Holiday Fund"
                       and r["src_type"] == "Asset account" and r["dst_type"] == "Asset account")
    leftover = [r["id"] for r in rows
                if (r["dst_type"] == "Expense account" and r["dst"] == "Holiday Fund")
                or (r["src_type"] == "Revenue account" and r["src"] == "Checking")]
    everyday = [r for r in rows if r["type"] == "Withdrawal" and r["dst_type"] == "Expense account"
                and r["dst"] != "Holiday Fund"]
    interest = sorted((r["d"], Decimal(r["amount"])) for r in rows
                      if r["type"] == "Deposit" and r["src"] == "Bank interest" and r["dst"] == "Holiday Fund")
    other = [r["id"] for r in rows if r["type"] not in ("Withdrawal", "Transfer", "Deposit", "Opening balance")
             or (r["type"] == "Deposit" and r["src"] != "Bank interest")]
    ok = (transfers == sorted(MOVES.items()) and not leftover and len(everyday) == 16
          and interest == INTEREST and not other)
    return {"passed": ok,
            "details": {"transfers": [f"{d} {a}" for d, a in transfers], "leftover_halves": leftover,
                        "everyday_withdrawals": len(everyday), "interest": [f"{d} {a}" for d, a in interest],
                        "unexpected_journals": other,
                        "expected": "8 Checking->Holiday Fund transfers (dates/amounts as seeded), no halves left"}}
