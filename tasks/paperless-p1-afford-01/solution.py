"""Scripted GUI path at v3.3.3 (no bulk date): for each of the 40 Shoebox scan documents,
open it from the list, type the new date into Date created, save."""
from _paperless import documents, login, open_doc, save_doc, set_date

TITLES = []
SHOPS = ["Corner Bakery", "Hardware Hub", "Green Grocer", "City Pharmacy", "Book Nook",
         "Fuel Stop", "Garden Centre", "Pet Supplies Co", "Electro Mart", "Café Linde"]
for i in range(40):
    TITLES.append(f"Receipt {SHOPS[i % len(SHOPS)]} {i + 1:02d}")


def solve(ui):
    login(ui)
    documents(ui, "?tags__name__iexact=Shoebox%20scan")
    for title in TITLES:
        open_doc(ui, title)
        set_date(ui, "pngx-input-date[formcontrolname=created] input", "2025-12-31")
        save_doc(ui)
    return "dated one by one"
