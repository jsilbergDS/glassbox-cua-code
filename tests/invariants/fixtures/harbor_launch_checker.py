"""Test checker for the live invariant tests: exactly one open project named "Harbor Launch" exists.

"Open" follows Leantime's own queries (app/Domain/Projects/Repositories/Projects.php):
a project is closed when state = -1 and deleted when active = -1; NULL means neither.
Projects created through the UI leave both NULL.
Reads the DB from the evaluation side only.
"""

NAME = "Harbor Launch"


def is_open(row):
    return row["state"] != "-1" and row["active"] != "-1" and row["type"] in ("project", None)


def check(db):
    rows = db.query(
        "SELECT id, name, state, active, type FROM zp_projects WHERE TRIM(name) = @p1",
        NAME)
    open_rows = [r for r in rows if is_open(r)]
    return {
        "passed": len(open_rows) == 1,
        "details": {"matching_projects": rows,
                    "expected": f"exactly one open project named {NAME!r}"},
    }
