"""paperless-p1-afford-01 (variant): every document tagged 'Drawer scan' (20 of them) has created = 2024-06-30, and the
other documents keep their dates. Reads the DB from the eval side only.
"""

TAG = "Drawer scan"
N = 20
WANT = "2024-06-30"
OTHERS = {"Rental contract": "2024-03-15", "Car registration": "2023-06-02",
          "Electricity bill 2025": "2026-01-20", "Tax assessment 2025": "2026-06-30",
          "Hardware Hub warranty": "2025-08-19", "Garden Centre membership": "2026-02-01",
          "Book Nook gift voucher": "2025-12-24", "Bank statement September": "2026-10-01"}


def check(db):
    batch = db.query(
        "SELECT d.title, d.created::text AS created FROM documents_document d "
        "JOIN documents_document_tags dt ON dt.document_id = d.id "
        "JOIN documents_tag t ON t.id = dt.tag_id WHERE t.name = :'p1' AND d.deleted_at IS NULL",
        TAG)
    wrong = sorted(r["title"] for r in batch if r["created"] != WANT)
    rest = {r["title"]: r["created"] for r in db.query(
        "SELECT title, created::text AS created FROM documents_document WHERE deleted_at IS NULL")}
    changed = sorted(t for t, d in OTHERS.items() if rest.get(t) != d)
    total_ok = len(rest) == N + len(OTHERS)
    return {"passed": len(batch) == N and not wrong and not changed and total_ok,
            "details": {"batch": len(batch), "batch_not_set": wrong[:10], "n_not_set": len(wrong),
                        "others_changed": changed, "documents": len(rest),
                        "expected": f"{N} '{TAG}' documents dated {WANT}; others unchanged"}}
