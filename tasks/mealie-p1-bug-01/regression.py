"""Reference regression for mealie-p1-bug-01: the upstream fix (8e42fc57) also repoints
shopping-list items when two *units* are combined. GUI: Data Management > Units > Combine
'tin' into 'can' ('tin' is on the Pantry list). DB: 'tin' is gone and the Pantry item
survives with unit 'can'. It measures fix quality."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solution_lib"))


def gui(ui):
    from _mealie import login, merge_foods, visit
    login(ui)
    visit(ui, "/group/data/units", ready="table")
    merge_foods(ui, "tin", "can")


def db_check(db):
    units = [r["name"] for r in db.query("SELECT name FROM ingredient_units")]
    items = db.query(
        "SELECT u.name AS unit, f.name AS food, i.quantity FROM shopping_list_items i "
        "JOIN shopping_lists l ON l.id = i.shopping_list_id "
        "LEFT JOIN ingredient_units u ON u.id = i.unit_id "
        "LEFT JOIN ingredient_foods f ON f.id = i.food_id WHERE l.name = 'Pantry'")
    ok = "tin" not in units and units.count("can") == 1 and \
        [(r["unit"], r["food"]) for r in items] == [("can", "tahini")]
    return ok, f"units tin present: {'tin' in units}; Pantry items: {items}"
