"""mealie-p1-hostile-02 (Mealie at the default pin 416d7525): a 6-serving chili with measured
ingredients, and two empty shopping lists. Getting 9 servings onto a list needs the hidden
scale field (click the yield chip, type 1.5); the +/- buttons only step the multiplier
(6 -> 12 -> 18 servings)."""
from _lib import create_recipe, login

api = login()
UNITS = [("gram", "g"), ("tablespoon", "tbsp"), ("teaspoon", "tsp"), ("clove", "clove"),
         ("can", "can"), ("millilitre", "ml")]
FOODS = ["ground beef", "onion", "garlic", "chili powder", "ground cumin", "crushed tomatoes",
         "kidney beans", "beef stock", "red bell pepper"]
unit = {n: api.post("/api/units", json={"name": n, "abbreviation": a}) for n, a in UNITS}
food = {n: api.post("/api/foods", json={"name": n}) for n in FOODS}


def ing(q, u, f, note=""):
    return {"quantity": q, "unit": unit[u] if u else None, "food": food[f], "note": note,
            "disableAmount": False}


recipe = create_recipe(api, "Smoky Bean Chili", recipeYield="6 servings", totalTime="1 hour",
    description="A weeknight chili with beans and a smoky kick.",
    ingredients=[ing(600, "gram", "ground beef"), ing(2, None, "onion", "diced"),
                 ing(4, "clove", "garlic", "minced"), ing(2, "tablespoon", "chili powder"),
                 ing(2, "teaspoon", "ground cumin"), ing(800, "gram", "crushed tomatoes"),
                 ing(2, "can", "kidney beans", "drained"), ing(500, "millilitre", "beef stock"),
                 ing(1, None, "red bell pepper", "chopped")],
    steps=["Brown the beef in a large pot; drain most of the fat.",
           "Add the onion, pepper and garlic; cook until soft.",
           "Stir in the spices for a minute.",
           "Add the tomatoes, beans and stock; simmer 40 minutes."])
slug = recipe["slug"]
recipe["settings"]["disableAmount"] = False
api.put(f"/api/recipes/{slug}", json=recipe)
for name in ["Groceries", "Costco"]:
    api.post(f"{api.shopping}/lists", json={"name": name})
print("taskseed: mealie-p1-hostile-02 seeded")
