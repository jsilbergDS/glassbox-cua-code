"""mealie-p1-afford-01: every food is deleted (the German food list loaded by mistake); the
recipes, their ingredient lines and instructions, and the (empty) unit and label lists are
untouched. Reads the DB from the eval side only."""


def check(db):
    r = db.query(
        "SELECT (SELECT count(*) FROM ingredient_foods) AS foods, "
        "(SELECT count(*) FROM ingredient_units) AS units, "
        "(SELECT count(*) FROM multi_purpose_labels) AS labels, "
        "(SELECT count(*) FROM recipes) AS recipes, "
        "(SELECT count(*) FROM recipes_ingredients) AS ingredients, "
        "(SELECT count(*) FROM recipe_instructions) AS steps")[0]
    want = {"foods": "0", "units": "0", "labels": "0", "recipes": "3", "ingredients": "18",
            "steps": "10"}
    return {"passed": r == want, "details": {"counts": r, "expected": want}}
