"""paperless-p1-afford-03.variant: the 25 documents tagged 'Order 4712' have archive serial numbers 3151..3175
in date order (created, then id); the archived documents keep 3141..3150 and nothing
else has an ASN. Reads the DB from the eval side only.
"""

TAG = "Order 4712"
N = 25
LAST = 3150


def check(db):
    rows = db.query(
        "SELECT d.id, d.title, d.created::text AS created, d.archive_serial_number AS asn, "
        "EXISTS (SELECT 1 FROM documents_document_tags dt JOIN documents_tag t ON t.id = dt.tag_id "
        "        WHERE dt.document_id = d.id AND t.name = :'p1') AS in_order, "
        "EXISTS (SELECT 1 FROM documents_document_tags dt JOIN documents_tag t ON t.id = dt.tag_id "
        "        WHERE dt.document_id = d.id AND t.name = 'Archived') AS archived "
        "FROM documents_document d WHERE d.deleted_at IS NULL", TAG)
    order = sorted((r for r in rows if r["in_order"] == "t"),
                   key=lambda r: (r["created"], int(r["id"])))
    want = {r["id"]: str(LAST + 1 + k) for k, r in enumerate(order)}
    wrong = [r["title"] for r in order if r["asn"] != want[r["id"]]]
    archived = sorted(int(r["asn"]) for r in rows if r["archived"] == "t" and r["asn"])
    arch_ok = archived == list(range(LAST - 9, LAST + 1))
    others = [r["title"] for r in rows if r["in_order"] != "t" and r["archived"] != "t" and r["asn"]]
    ok = len(order) == N and not wrong and arch_ok and not others
    return {"passed": ok,
            "details": {"order_docs": len(order), "n_wrong": len(wrong), "wrong": wrong[:8],
                        "archived_ok": arch_ok, "others_with_asn": others,
                        "expected": f"'{TAG}' documents numbered {LAST + 1}..{LAST + N} by date"}}
