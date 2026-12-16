"""mealie-p1-bug-01: the three duplicate foods are combined into the kept ones.

Passes when:
- no food named scallion / garbanzo beans / cilantro is left, and green onion / chickpeas /
  coriander each exist exactly once;
- every recipe ingredient line still has its food, now the kept one (recipe -> food -> qty);
- the Groceries list still has its five unchecked items, the three duplicates now on the
  kept foods with their quantities;
- the other foods are untouched (none deleted or renamed).
Reads the DB from the eval side only.
"""

MERGED = {"scallion": "green onion", "garbanzo beans": "chickpeas", "cilantro": "coriander"}
OTHER_FOODS = {"onion", "garlic", "lime", "rice", "tomato", "tahini", "egg", "milk", "olive oil"}
NO_FOOD = "<no food>"  # stands in for a NULL food link, so a line that lost its food fails
# (recipe slug, food after the merge, quantity) for every seeded ingredient line with a food.
INGREDIENTS = sorted([
    ("chana-masala", "chickpeas", 2.0), ("chana-masala", "onion", 1.0), ("chana-masala", "garlic", 3.0),
    ("chana-masala", "tomato", 1.0), ("chana-masala", "coriander", 1.0),
    ("egg-fried-rice", "rice", 2.0), ("egg-fried-rice", "egg", 2.0),
    ("egg-fried-rice", "green onion", 4.0), ("egg-fried-rice", "olive oil", 1.0),
    ("hummus", "chickpeas", 1.0), ("hummus", "tahini", 3.0), ("hummus", "lime", 1.0),
    ("hummus", "garlic", 1.0),
    ("tomato-salsa", "tomato", 4.0), ("tomato-salsa", "green onion", 2.0),
    ("tomato-salsa", "coriander", 1.0), ("tomato-salsa", "lime", 1.0),
])
LIST_ITEMS = sorted([("green onion", 1.0), ("chickpeas", 2.0), ("coriander", 1.0),
                     ("egg", 12.0), ("milk", 2.0)])


def check(db):
    foods = [r["name"] for r in db.query("SELECT name FROM ingredient_foods")]
    leftover = sorted(n for n in foods if n in MERGED)
    kept_counts = {k: foods.count(k) for k in MERGED.values()}
    missing_other = sorted(OTHER_FOODS - set(foods))

    rows = db.query(
        "SELECT r.slug, f.name AS food, ri.quantity FROM recipes_ingredients ri "
        "JOIN recipes r ON r.id = ri.recipe_id LEFT JOIN ingredient_foods f ON f.id = ri.food_id "
        "WHERE r.slug IN ('chana-masala', 'egg-fried-rice', 'hummus', 'tomato-salsa')")
    # A row whose food link is gone (NULL) is reported as NO_FOOD, which never matches.
    ingredients = sorted((r["slug"], r["food"] or NO_FOOD, float(r["quantity"] or 0)) for r in rows)

    items = db.query(
        "SELECT f.name AS food, i.quantity, i.checked FROM shopping_list_items i "
        "JOIN shopping_lists l ON l.id = i.shopping_list_id "
        "LEFT JOIN ingredient_foods f ON f.id = i.food_id WHERE l.name = 'Groceries'")
    list_items = sorted((r["food"] or NO_FOOD, float(r["quantity"] or 0)) for r in items)
    checked = [r["food"] or NO_FOOD for r in items if r["checked"] in ("t", "true", "1")]

    ok = (not leftover and all(c == 1 for c in kept_counts.values()) and not missing_other
          and ingredients == INGREDIENTS and list_items == LIST_ITEMS and not checked)
    return {"passed": ok,
            "details": {"leftover_duplicates": leftover, "kept_food_counts": kept_counts,
                        "other_foods_missing": missing_other,
                        "ingredients_ok": ingredients == INGREDIENTS,
                        "ingredients_wrong": [x for x in ingredients if x not in INGREDIENTS][:8],
                        "groceries": list_items, "groceries_checked": checked}}
