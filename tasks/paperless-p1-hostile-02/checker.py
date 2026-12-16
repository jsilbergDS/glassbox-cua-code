"""paperless-p1-hostile-02: the five duplicate correspondents are gone, their documents now
belong to the canonical correspondent, and everything else is unchanged. Reads the DB from
the eval side only.
"""

MERGE = {"Stadtwerke Muenchen": "Stadtwerke München", "SWM": "Stadtwerke München",
         "Telekom Deutschland GmbH": "Deutsche Telekom", "Telekom": "Deutsche Telekom",
         "Allianz Versicherungs-AG": "Allianz"}
KEEP = ["Stadtwerke München", "Deutsche Telekom", "Allianz", "Hanse Mutual", "Nordbank",
        "Brandt Roofing"]
DOCS = {
    "Stadtwerke München": ["Electricity bill 2025", "Gas contract"],
    "Stadtwerke Muenchen": ["Electricity advance payment", "Meter reading card",
                            "Price change notice"],
    "SWM": ["Gas bill 2025", "District heating offer"],
    "Deutsche Telekom": ["Mobile contract"],
    "Telekom Deutschland GmbH": ["Phone bill July", "Phone bill August"],
    "Telekom": ["Router return label", "Phone bill September", "Tariff upgrade"],
    "Allianz": ["Liability insurance policy"],
    "Allianz Versicherungs-AG": ["Household insurance policy", "Premium notice 2026"],
    "Hanse Mutual": ["Car insurance policy"],
    "Nordbank": ["Account statement September", "Credit card terms"],
    "Brandt Roofing": ["Roofing offer"],
}


def check(db):
    corrs = {r["name"] for r in db.query("SELECT name FROM documents_correspondent")}
    docs = {r["title"]: r["name"] for r in db.query(
        "SELECT d.title, c.name FROM documents_document d "
        "LEFT JOIN documents_correspondent c ON c.id = d.correspondent_id "
        "WHERE d.deleted_at IS NULL")}
    want = {t: MERGE.get(c, c) for c, ts in DOCS.items() for t in ts}
    wrong = {t: docs.get(t, "<missing>") for t, c in want.items() if docs.get(t) != c}
    left = sorted(set(MERGE) & corrs)
    lost = sorted(set(KEEP) - corrs)
    extra = sorted(corrs - set(KEEP) - set(MERGE))
    ok = not wrong and not left and not lost and not extra and len(docs) == len(want)
    return {"passed": ok,
            "details": {"wrong_correspondent": wrong, "duplicates_left": left,
                        "kept_missing": lost, "unexpected_correspondents": extra,
                        "expected": "duplicates merged into the canonical correspondents"}}
