"""Scripted GUI path at v3.3.3 (no bulk link): open each House purchase document, add the
Related documents field if it is not there yet, pick every other document not yet linked
(reverse links fill in automatically, so later documents need fewer picks), save."""
from _paperless import add_custom_field, documents, link_document, login, open_doc, save_doc

TITLES = ["Purchase contract", "Mortgage offer", "Mortgage contract", "Land registry extract",
          "Building survey", "Energy certificate", "Notary invoice",
          "Property transfer tax notice", "Buildings insurance policy", "Handover protocol"]


def solve(ui):
    login(ui)
    documents(ui, "?tags__name__iexact=House%20purchase")
    for i, title in enumerate(TITLES):
        open_doc(ui, title)
        if not ui.page.locator("pngx-input-document-link").count():
            add_custom_field(ui, "Related documents")
        for other in TITLES[i + 1:]:
            link_document(ui, other)
        if i < len(TITLES) - 1:
            save_doc(ui)
    return "linked one by one"
