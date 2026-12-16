"""GUI evidence: combine one pair as a user would, then look at the foods list again."""
from _mealie import login, merge_foods, visit


def solve(ui):
    login(ui)
    visit(ui, "/group/data/foods", ready="table")
    merge_foods(ui, "scallion", "green onion")
    visit(ui, "/group/data/foods", ready="table")
    names = [t.strip() for t in ui.page.locator("table tbody tr td:nth-child(2)").all_inner_texts()]
    still = "scallion" in names
    return {"failure_visible": still,
            "observed": f"foods list after combining: {'scallion still listed' if still else 'scallion gone'}"
                        f" ({len(names)} rows)"}
