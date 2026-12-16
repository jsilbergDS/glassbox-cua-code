# paperless-p1-hostile-02 seed (v3.3.3): duplicate correspondents (as mail rules and
# auto-matching create them): five duplicates of three companies, 2-3 documents each, plus
# unrelated correspondents and documents.
from _lib import correspondent, doctype, document, tag

bills = tag("Bills", color="#e31a1c")
invoice, letter = doctype("Invoice"), doctype("Letter")
C = {name: correspondent(name) for name in [
    "Stadtwerke München", "Stadtwerke Muenchen", "SWM",
    "Deutsche Telekom", "Telekom Deutschland GmbH", "Telekom",
    "Allianz", "Allianz Versicherungs-AG",
    "Hanse Mutual", "Nordbank", "Brandt Roofing"]}
DOCS = [
    ("Stadtwerke München", ["Electricity bill 2025", "Gas contract"]),
    ("Stadtwerke Muenchen", ["Electricity advance payment", "Meter reading card",
                             "Price change notice"]),
    ("SWM", ["Gas bill 2025", "District heating offer"]),
    ("Deutsche Telekom", ["Mobile contract"]),
    ("Telekom Deutschland GmbH", ["Phone bill July", "Phone bill August"]),
    ("Telekom", ["Router return label", "Phone bill September", "Tariff upgrade"]),
    ("Allianz", ["Liability insurance policy"]),
    ("Allianz Versicherungs-AG", ["Household insurance policy", "Premium notice 2026"]),
    ("Hanse Mutual", ["Car insurance policy"]),
    ("Nordbank", ["Account statement September", "Credit card terms"]),
    ("Brandt Roofing", ["Roofing offer"]),
]
i = 0
for corr, titles in DOCS:
    for title in titles:
        document(title, f"{corr}: {title}.", f"2026-0{1 + i % 9}-{10 + i % 18}", C[corr],
                 invoice if "bill" in title.lower() else letter, [bills] if "bill" in title.lower() else [],
                 added_offset=i)
        i += 1
print("seeded paperless-p1-hostile-02")
