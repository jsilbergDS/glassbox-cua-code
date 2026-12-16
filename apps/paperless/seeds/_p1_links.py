"""Shared data for paperless-p1-hostile-04: a set of documents that belong
together, a document-link field, and one pre-existing link elsewhere that must survive."""
from _lib import correspondent, doclink_field, doctype, document, set_link, tag


def seed(group_tag, titles):
    field = doclink_field("Related documents")
    grp = tag(group_tag, color="#6a3d9a")
    other = tag("Bills", color="#e31a1c")
    letter = doctype("Letter")
    notary = correspondent("Notary Albers")
    for i, title in enumerate(titles):
        document(title, f"{title}. Part of the file '{group_tag}'.", f"2026-0{1 + i % 9}-1{i % 9}",
                 notary, letter, [grp], added_offset=i)
    a = document("Electricity bill 2025", "Annual electricity bill.", "2026-01-20", None, letter,
                 [other], added_offset=50)
    b = document("Electricity contract", "Supply contract, 24 months.", "2024-12-01", None,
                 letter, [other], added_offset=51)
    set_link(a, field, [b])
    set_link(b, field, [a])
    for j, t in enumerate(["Water bill Q1", "Phone bill March", "Parking permit"]):
        document(t, f"{t}.", "2026-03-0{}".format(j + 1), None, letter, [other], added_offset=60 + j)
