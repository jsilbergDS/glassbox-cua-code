"""Variant solve with the reference feature (a set_created bulk-edit method): one POST from
the browsable API at /api/documents/bulk_edit/, selecting the batch by tag name."""
from _paperless import api_post_form, login


def solve(ui):
    login(ui)
    return api_post_form(ui, "/api/documents/bulk_edit/", {
        "all": True, "filters": {"tags__name__iexact": "Drawer scan"},
        "method": "set_created", "parameters": {"created": "2024-06-30"}})
