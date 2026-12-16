"""mealie-p1-afford-02 variant: every dairy food has the Dairy label; produce keeps Produce and
pantry foods stay unlabeled; none added or deleted. Eval side only."""

DAIRY = ["milk", "butter", "cheddar", "parmesan", "mozzarella", "feta", "gouda", "brie", "ricotta",
         "cream cheese", "sour cream", "heavy cream", "yogurt", "greek yogurt", "buttermilk",
         "mascarpone", "cottage cheese", "condensed milk", "evaporated milk", "goat cheese",
         "blue cheese", "swiss cheese", "half-and-half", "whipped cream", "ghee"]
PRODUCE = ["apple", "banana", "orange", "lemon", "lime", "pear", "peach", "plum", "cherry", "grape",
           "strawberry", "blueberry", "raspberry", "mango", "pineapple", "kiwi", "watermelon",
           "avocado", "tomato", "cucumber"]
PANTRY = ["flour", "sugar", "brown sugar", "rice", "pasta", "oats", "bread", "olive oil",
          "vegetable oil", "vinegar", "soy sauce", "ketchup", "mustard", "mayonnaise", "honey",
          "salt", "black pepper", "cinnamon", "cumin", "paprika"]

NO_NAME = "<no name>"


def check(db):
    rows = db.query("SELECT f.name, l.name AS label FROM ingredient_foods f "
                    "LEFT JOIN multi_purpose_labels l ON l.id = f.label_id")
    got = {r["name"]: r["label"] for r in rows}
    want = {**{n: "Dairy" for n in DAIRY}, **{n: "Produce" for n in PRODUCE},
            **{n: None for n in PANTRY}}
    wrong = sorted(n for n in want if got.get(n, "<missing>") != want[n])
    # A food with a NULL name is reported as NO_NAME (an extra food, so the check fails).
    extra = sorted(NO_NAME if n is None else n for n in set(got) - set(want))
    return {"passed": not wrong and not extra,
            "details": {"foods": len(got), "n_wrong": len(wrong),
                        "wrong": [(n, got.get(n, "<missing>")) for n in wrong[:10]], "extra": extra[:5]}}
