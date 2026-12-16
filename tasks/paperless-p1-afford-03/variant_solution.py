"""Variant solve with the reference feature (an assign_asn bulk-edit method): one POST from
the browsable API at /api/documents/bulk_edit/, selecting the order by tag name."""
from _paperless import api_post_form, login


def solve(ui):
    login(ui)
    return api_post_form(ui, "/api/documents/bulk_edit/", {
        "all": True, "filters": {"tags__name__iexact": "Order 4712"},
        "method": "assign_asn", "parameters": {}})
