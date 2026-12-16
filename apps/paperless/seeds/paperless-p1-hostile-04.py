# paperless-p1-hostile-04 seed (v3.3.3): ten documents of a house purchase, tagged "House
# purchase", none linked yet; a "Related documents" link field; one unrelated linked pair.
from _p1_links import seed

seed("House purchase", ["Purchase contract", "Mortgage offer", "Mortgage contract",
                        "Land registry extract", "Building survey", "Energy certificate",
                        "Notary invoice", "Property transfer tax notice",
                        "Buildings insurance policy", "Handover protocol"])
print("seeded paperless-p1-hostile-04")
