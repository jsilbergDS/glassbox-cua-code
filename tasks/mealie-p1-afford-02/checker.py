"""mealie-p1-afford-02: every fruit and vegetable has the Produce label; every other food keeps
its seeded label (dairy unlabeled, meat/fish and pantry as they were); none added or deleted.
Reads the DB from the eval side only."""

PRODUCE = ["apple", "banana", "orange", "lemon", "lime", "pear", "peach", "plum", "cherry", "grape",
           "strawberry", "blueberry", "raspberry", "mango", "pineapple", "kiwi", "watermelon",
           "avocado", "tomato", "cucumber", "carrot", "potato", "sweet potato", "onion", "red onion",
           "garlic", "celery", "broccoli", "cauliflower", "spinach", "kale", "lettuce", "cabbage",
           "zucchini", "eggplant", "bell pepper", "mushroom", "asparagus", "green beans", "leek"]
DAIRY = ["milk", "butter", "cheddar", "parmesan", "mozzarella", "feta", "gouda", "brie", "ricotta",
         "cream cheese", "sour cream", "heavy cream", "yogurt"]
MEAT = ["chicken breast", "ground beef", "bacon", "salmon", "shrimp", "pork chop", "sausage", "egg"]
PANTRY = ["flour", "sugar", "brown sugar", "rice", "pasta", "oats", "bread", "olive oil",
          "vegetable oil", "vinegar", "soy sauce", "ketchup", "mustard", "mayonnaise", "honey",
          "salt", "black pepper", "cinnamon", "cumin", "paprika", "baking powder", "baking soda",
          "chocolate chips", "peanut butter", "coffee", "tea", "chicken stock", "canned tuna"]

NO_NAME = "<no name>"


def check(db):
    rows = db.query("SELECT f.name, l.name AS label FROM ingredient_foods f "
                    "LEFT JOIN multi_purpose_labels l ON l.id = f.label_id")
    got = {r["name"]: r["label"] for r in rows}
    want = {**{n: "Produce" for n in PRODUCE}, **{n: None for n in DAIRY},
            **{n: "Meat & Fish" for n in MEAT}, **{n: "Pantry" for n in PANTRY}}
    wrong = sorted(n for n in want if got.get(n, "<missing>") != want[n])
    # A food with a NULL name is reported as NO_NAME (an extra food, so the check fails).
    extra = sorted(NO_NAME if n is None else n for n in set(got) - set(want))
    labels = sorted(r["name"] for r in db.query("SELECT name FROM multi_purpose_labels"))
    ok = not wrong and not extra and labels == sorted(["Produce", "Dairy", "Meat & Fish", "Pantry", "Frozen"])
    return {"passed": ok, "details": {"foods": len(got), "n_wrong": len(wrong),
                                      "wrong": [(n, got.get(n, "<missing>")) for n in wrong[:10]],
                                      "extra": extra[:5], "labels": labels}}
