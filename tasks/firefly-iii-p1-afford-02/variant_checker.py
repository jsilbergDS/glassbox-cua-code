"""firefly-iii-p1-afford-02 (variant): each of the 10 'porto-weekend' withdrawals (August
2026) has exactly one copy with the same description, amount, source and destination, dated
the same day of November 2026; the originals are unchanged and nothing else was added.
Reads the DB only.
"""

TAG, MONTH, TARGET = "porto-weekend", "2026-08", "2026-11"
N_TRIP, N_SEEDED = 10, 31  # trip rows; all seeded journals (incl. the opening balance)


def journals(db):
    return db.query(
        "SELECT j.id, j.description, DATE(j.date) AS d, tt.type, "
        "src.account_id AS src, dst.account_id AS dst, dst.amount "
        "FROM transaction_journals j JOIN transaction_types tt ON tt.id = j.transaction_type_id "
        "JOIN transactions src ON src.transaction_journal_id = j.id AND src.amount < 0 AND src.deleted_at IS NULL "
        "JOIN transactions dst ON dst.transaction_journal_id = j.id AND dst.amount > 0 AND dst.deleted_at IS NULL "
        "WHERE j.deleted_at IS NULL")


def check(db):
    rows = journals(db)
    tagged = {r["journal_id"] for r in db.query(
        "SELECT tj.transaction_journal_id AS journal_id FROM tag_transaction_journal tj "
        "JOIN tags t ON t.id = tj.tag_id WHERE t.tag = @p1", TAG)}
    originals = [r for r in rows if r["d"].startswith(MONTH) and r["id"] in tagged]
    key = lambda r, d: (r["description"], r["src"], r["dst"], r["amount"], d)
    want = {key(r, TARGET + r["d"][7:]) for r in originals}
    copies = [r for r in rows if r["d"].startswith(TARGET)]
    got = [key(r, r["d"]) for r in copies]
    missing = sorted(str(k[0]) + " " + k[4] for k in want - set(got))
    extra = sorted(str(k[0]) + " " + k[4] for k in got if k not in want)
    dup = len(got) != len(set(got))
    ok = (len(originals) == N_TRIP and not missing and not extra and not dup
          and len(rows) == N_SEEDED + N_TRIP)
    return {"passed": ok, "details": {"originals_in_place": len(originals), "copies": len(copies),
                                      "missing": missing[:6], "unexpected": extra[:6], "duplicates": dup,
                                      "journals": len(rows), "expected_journals": N_SEEDED + N_TRIP}}
