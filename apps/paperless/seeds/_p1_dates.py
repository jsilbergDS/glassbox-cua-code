"""Shared data for paperless-p1-afford-01 and its variant: a batch of receipts scanned in one
go (all dated the scan day) among ordinary documents."""
from _lib import correspondent, doctype, document, tag

SHOPS = ["Corner Bakery", "Hardware Hub", "Green Grocer", "City Pharmacy", "Book Nook",
         "Fuel Stop", "Garden Centre", "Pet Supplies Co", "Electro Mart", "Café Linde"]


def seed(batch_tag, n, scan_day, item_word):
    receipts = correspondent("Various shops")
    rdt = doctype("Receipt")
    letter = doctype("Letter")
    batch = tag(batch_tag, color="#b15928")
    house = tag("House", color="#33a02c")
    for i in range(n):
        shop = SHOPS[i % len(SHOPS)]
        document(f"{item_word} {shop} {i + 1:02d}",
                 f"{shop}. Receipt no. {4100 + i * 7}. Total {9 + (i * 13) % 80}.{(i * 37) % 100:02d} "
                 "EUR. Thank you for your purchase.", scan_day, receipts, rdt, [batch],
                 added_offset=i)
    others = [("Rental contract", "Lease for Lindenweg 12, from 2024-04-01.", "2024-03-15"),
              ("Car registration", "Vehicle registration HH-TS 4410.", "2023-06-02"),
              ("Electricity bill 2025", "Annual electricity bill, 1,104.20 EUR.", "2026-01-20"),
              ("Tax assessment 2025", "Income tax assessment for 2025.", "2026-06-30"),
              ("Hardware Hub warranty", "Warranty card for a cordless drill.", "2025-08-19"),
              ("Garden Centre membership", "Membership card, valid through 2026.", "2026-02-01"),
              ("Book Nook gift voucher", "Gift voucher, 25 EUR.", "2025-12-24"),
              ("Bank statement September", "Account statement 09/2026.", "2026-10-01")]
    for j, (title, content, created) in enumerate(others):
        document(title, content, created, None, letter, [house], added_offset=100 + j)
