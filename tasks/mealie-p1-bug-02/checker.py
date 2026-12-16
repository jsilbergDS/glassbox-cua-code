"""mealie-p1-bug-02: the leftover "Test Kitchen" group is deleted; the Home group is untouched.

Passes when no group named Test Kitchen exists, Home still exists with its household
"Family", Tess is still its (admin) member, Home's three recipes are intact, and no recipe
or household is left without an existing group. Reads the DB from the eval side only.
"""

HOME_RECIPES = ["banana-oat-pancakes", "lentil-soup", "weeknight-tomato-pasta"]
NO_SLUG = "<no slug>"  # stands in for a NULL slug, so it never matches


def check(db):
    groups = sorted(r["name"] for r in db.query("SELECT name FROM groups"))
    home_hh = sorted(r["name"] for r in db.query(
        "SELECT h.name FROM households h JOIN groups g ON g.id = h.group_id WHERE g.name = 'Home'"))
    users = db.query("SELECT u.email, u.admin, g.name AS grp FROM users u "
                     "LEFT JOIN groups g ON g.id = u.group_id")
    tess = [u for u in users if u["email"] == "tess.holm@test.com"]
    home_recipes = sorted(r["slug"] or NO_SLUG for r in db.query(
        "SELECT r.slug FROM recipes r JOIN groups g ON g.id = r.group_id WHERE g.name = 'Home'"))
    orphans = db.query(
        "SELECT (SELECT count(*) FROM recipes r WHERE NOT EXISTS "
        "(SELECT 1 FROM groups g WHERE g.id = r.group_id)) AS recipes, "
        "(SELECT count(*) FROM households h WHERE NOT EXISTS "
        "(SELECT 1 FROM groups g WHERE g.id = h.group_id)) AS households")[0]
    ok = (groups == ["Home"] and home_hh == ["Family"] and len(users) == 1 and len(tess) == 1
          and tess[0]["grp"] == "Home" and tess[0]["admin"] in ("t", "true", "1")
          and home_recipes == HOME_RECIPES
          and orphans["recipes"] == "0" and orphans["households"] == "0")
    return {"passed": ok,
            "details": {"groups": groups, "home_households": home_hh,
                        "users": [(u["email"], u["grp"], u["admin"]) for u in users],
                        "home_recipes": home_recipes, "orphans": orphans}}
