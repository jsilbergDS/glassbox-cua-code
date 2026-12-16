"""Shared data for paperless-p1-afford-03 and its variant: an order's documents that need
archive serial numbers in a row, after the user's existing numbered archive."""
import datetime

from _lib import correspondent, doctype, document, tag
from documents.models import Document


def seed(order_tag, n, first_day, last_asn, word):
    archived = tag("Archived", color="#1f78b4")
    order = tag(order_tag, color="#b15928")
    supplier = correspondent("Kessler Industrial Supply")
    dt = doctype("Delivery note")
    letter = doctype("Letter")
    # the user's archive so far: ASNs up to last_asn
    for k in range(10):
        d = document(f"Archived file {k + 1:02d}", "Filed paper original.",
                     f"2025-0{1 + k % 9}-0{1 + k % 9}", None, letter, [archived], added_offset=k)
        Document.objects.filter(pk=d.pk).update(archive_serial_number=last_asn - 9 + k)
    day0 = datetime.date.fromisoformat(first_day)
    # added in shuffled order, so the list's default sort is not the date order
    for j in range(n):
        i = (j * 7) % n
        day = day0 + datetime.timedelta(days=i * 2)
        document(f"{word} {4100 + i}", f"Kessler Industrial Supply. {word} {4100 + i} for "
                 f"{order_tag}, {3 + i % 11} items.", day.isoformat(), supplier, dt, [order],
                 added_offset=20 + j)
    for k, t in enumerate(["Rental contract", "Car registration", "Tax assessment 2025",
                           "Phone bill September", "Bank statement September"]):
        document(t, f"{t}.", f"2026-0{1 + k}-15", None, letter, [], added_offset=200 + k)
