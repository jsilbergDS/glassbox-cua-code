"""Scripted GUI path at v3.3.3 (no bulk ASN): in date order, open each Order 4711 document,
press the ASN field's "+1" (next free number) and save."""
from _paperless import documents, login, open_doc, save_doc


def solve(ui):
    login(ui)
    documents(ui, "?sort=created")
    r = ui.page.request.get(ui.base + "/api/documents/",
                            params={"tags__name__iexact": "Order 4711", "ordering": "created,id",
                                    "page_size": 100})
    for d in r.json()["results"]:
        open_doc(ui, d["title"])
        ui.click("pngx-input-number[formcontrolname=archive_serial_number] button:has-text('+1')")
        ui.page.wait_for_timeout(500)
        save_doc(ui)
    return "numbered one by one"
