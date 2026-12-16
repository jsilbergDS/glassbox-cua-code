"""Reference regression for mealie-p1-bug-03: the upstream fix (458e6dc4) also cascades a
user's shopping lists. GUI: Admin > Users > delete Alex (no meal plans, two shopping lists of
his own). DB: Alex is gone. It measures fix quality."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solution_lib"))


def gui(ui):
    from _mealie import delete_row, login, visit
    login(ui)
    visit(ui, "/admin/manage/users", ready="td:text-is('alex.moreau@test.com')")
    delete_row(ui, "alex.moreau@test.com")


def db_check(db):
    rows = db.query("SELECT email FROM users WHERE email = 'alex.moreau@test.com'")
    return (not rows, f"Alex's account still present: {bool(rows)}")
