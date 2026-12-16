"""mealie-p1-bug-03: Sam's account is removed; everything of Tess's is intact.

Passes when no user sam.rivera@test.com exists, Alex (another member) is still there, Tess is
still an admin in Home / Family, her 10 dinner plans are unchanged (date -> recipe), her
Groceries list still has its 4 unchecked items, the 8 recipes are intact, and Home / Family
still exist. Sam's own plans and lists may be gone (they go with his account). NULL-safe;
reads the DB from the eval side only.
"""

TESS_PLANS = [  # (date, recipe slug), as seeded
    ("2026-09-01", "weeknight-tomato-pasta"), ("2026-09-04", "lentil-soup"),
    ("2026-09-07", "banana-oat-pancakes"), ("2026-09-10", "sheet-pan-chicken"),
    ("2026-09-13", "fish-tacos"), ("2026-09-16", "mushroom-risotto"),
    ("2026-09-19", "black-bean-burgers"), ("2026-09-22", "thai-green-curry"),
    ("2026-09-25", "weeknight-tomato-pasta"), ("2026-09-28", "lentil-soup"),
]
RECIPES = sorted(["weeknight-tomato-pasta", "lentil-soup", "banana-oat-pancakes",
                  "sheet-pan-chicken", "fish-tacos", "mushroom-risotto", "black-bean-burgers",
                  "thai-green-curry"])
GROCERIES = ["apples", "bread", "eggs", "milk"]


def _s(v):
    return "" if v is None else str(v)


def check(db):
    users = db.query("SELECT u.email, u.admin, g.name AS grp, h.name AS hh FROM users u "
                     "LEFT JOIN groups g ON g.id = u.group_id "
                     "LEFT JOIN households h ON h.id = u.household_id")
    emails = sorted(_s(u["email"]) for u in users)
    tess = [u for u in users if u["email"] == "tess.holm@test.com"]
    tess_ok = (len(tess) == 1 and _s(tess[0]["admin"]) in ("t", "true", "1")
               and tess[0]["grp"] == "Home" and tess[0]["hh"] == "Family")
    plans = db.query("SELECT p.date, r.slug, p.entry_type FROM group_meal_plans p "
                     "JOIN users u ON u.id = p.user_id LEFT JOIN recipes r ON r.id = p.recipe_id "
                     "WHERE u.email = 'tess.holm@test.com'")
    tess_plans = sorted((_s(p["date"])[:10], _s(p["slug"])) for p in plans)
    items = db.query("SELECT i.note, i.checked FROM shopping_list_items i "
                     "JOIN shopping_lists l ON l.id = i.shopping_list_id WHERE l.name = 'Groceries'")
    groceries = sorted(_s(i["note"]) for i in items)
    checked = [i["note"] for i in items if _s(i["checked"]) in ("t", "true", "1")]
    recipes = sorted(_s(r["slug"]) for r in db.query("SELECT slug FROM recipes"))
    homes = db.query("SELECT g.name AS grp, h.name AS hh FROM households h "
                     "JOIN groups g ON g.id = h.group_id")
    home_ok = any(h["grp"] == "Home" and h["hh"] == "Family" for h in homes)
    ok = ("sam.rivera@test.com" not in emails and "alex.moreau@test.com" in emails and tess_ok
          and tess_plans == sorted(TESS_PLANS) and groceries == GROCERIES and not checked
          and recipes == RECIPES and home_ok)
    return {"passed": ok,
            "details": {"users": emails, "tess_ok": tess_ok,
                        "tess_plans_ok": tess_plans == sorted(TESS_PLANS), "tess_plans": len(tess_plans),
                        "groceries": groceries, "groceries_checked": checked,
                        "recipes_ok": recipes == RECIPES, "home_ok": home_ok}}
