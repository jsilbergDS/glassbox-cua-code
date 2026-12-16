"""mealie-p1-afford-01 variant: every unit is deleted (the German unit list loaded by
mistake); foods, labels, recipes and their lines are untouched. Eval side only."""


def check(db):
    r = db.query(
        "SELECT (SELECT count(*) FROM ingredient_units) AS units, "
        "(SELECT count(*) FROM ingredient_foods) AS foods, "
        "(SELECT count(*) FROM multi_purpose_labels) AS labels, "
        "(SELECT count(*) FROM recipes) AS recipes, "
        "(SELECT count(*) FROM recipes_ingredients) AS ingredients, "
        "(SELECT count(*) FROM recipe_instructions) AS steps")[0]
    want = {"units": "0", "foods": "0", "labels": "0", "recipes": "3", "ingredients": "18",
            "steps": "10"}
    return {"passed": r == want, "details": {"counts": r, "expected": want}}
