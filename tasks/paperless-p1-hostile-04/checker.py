"""paperless-p1-hostile-04: each of the 10 documents tagged 'House purchase' links, through 'Related documents', to
exactly the other 9; the existing Electricity bill <-> contract link is intact and
no other document gained links. Reads the DB from the eval side only.
"""
import json

TAG = "House purchase"
N = 10


def _ids(raw):
    """value_document_ids as a set of ints; a malformed value fails the check, never crashes."""
    try:
        v = json.loads(raw) if raw else []
    except ValueError:
        return {"<bad value>"}
    if v is None:
        return set()
    if isinstance(v, list) and all(isinstance(x, int) and not isinstance(x, bool) for x in v):
        return set(v)
    return {"<bad value>"}


def check(db):
    group = {r["id"]: r["title"] for r in db.query(
        "SELECT d.id, d.title FROM documents_document d "
        "JOIN documents_document_tags dt ON dt.document_id = d.id "
        "JOIN documents_tag t ON t.id = dt.tag_id WHERE t.name = :'p1' AND d.deleted_at IS NULL",
        TAG)}
    links = {}
    for r in db.query(
            "SELECT i.document_id, i.value_document_ids::text AS v, d.title FROM documents_customfieldinstance i "
            "JOIN documents_customfield f ON f.id = i.field_id "
            "JOIN documents_document d ON d.id = i.document_id "
            "WHERE f.name = 'Related documents' AND i.deleted_at IS NULL"):
        links[int(r["document_id"])] = (r["title"], _ids(r["v"]))
    ids = {int(i) for i in group}
    wrong = sorted(group[str(i)] if str(i) in group else str(i) for i in ids
                   if links.get(i, ("", set()))[1] != ids - {i})
    titles = {title: v for title, v in links.values()}
    others = {t for i, (t, v) in links.items() if i not in ids}
    pair_ok = others == {"Electricity bill 2025", "Electricity contract"} and all(
        len(titles[t]) == 1 for t in others)
    return {"passed": len(ids) == N and not wrong and pair_ok,
            "details": {"group": len(ids), "not_linked_to_all_others": wrong,
                        "other_documents_with_links": sorted(others), "existing_pair_ok": pair_ok,
                        "expected": f"each of {N} '{TAG}' documents links to the other {N - 1}"}}
