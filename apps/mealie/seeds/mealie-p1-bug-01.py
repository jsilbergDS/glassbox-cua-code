"""mealie-p1-bug-01 (Mealie v3.24.0): duplicate foods, each of the three duplicates still on
the Groceries shopping list, so combining them hits the food-merge foreign key (#3624)."""
from _lib import create_recipe, login

api = login()

FOODS = ["green onion", "scallion", "chickpeas", "garbanzo beans", "coriander", "cilantro",
         "onion", "garlic", "lime", "rice", "tomato", "tahini", "egg", "milk", "olive oil"]
UNITS = [("can", "can"), ("tin", "tin"), ("bunch", "bunch"), ("gram", "g"), ("tablespoon", "tbsp"),
         ("cup", "cup"), ("clove", "clove")]
food = {n: api.post("/api/foods", json={"name": n}) for n in FOODS}
unit = {n: api.post("/api/units", json={"name": n, "abbreviation": a}) for n, a in UNITS}


def ing(q, u, f, note=""):
    return {"quantity": q, "unit": unit[u] if u else None, "food": food[f], "note": note}


create_recipe(api, "Chana Masala", recipeYield="4 servings", ingredients=[
    ing(2, "can", "garbanzo beans", "drained"), ing(1, None, "onion", "finely chopped"),
    ing(3, "clove", "garlic"), ing(1, None, "tomato", "diced"), ing(1, "bunch", "cilantro", "to serve")],
    steps=["Fry the onion until golden.", "Add garlic and tomato; cook 5 minutes.",
           "Add the beans with a splash of water and simmer 15 minutes.", "Top with the herbs."])
create_recipe(api, "Egg Fried Rice", recipeYield="2 servings", ingredients=[
    ing(2, "cup", "rice", "cooked and cooled"), ing(2, None, "egg"), ing(4, None, "scallion", "sliced"),
    ing(1, "tablespoon", "olive oil")],
    steps=["Scramble the eggs and set aside.", "Fry the rice until hot.",
           "Stir the eggs and onions back in."])
create_recipe(api, "Hummus", recipeYield="6 servings", ingredients=[
    ing(1, "can", "chickpeas"), ing(3, "tablespoon", "tahini"), ing(1, None, "lime", "juiced"),
    ing(1, "clove", "garlic")],
    steps=["Blend everything with a little water until smooth."])
create_recipe(api, "Tomato Salsa", recipeYield="4 servings", ingredients=[
    ing(4, None, "tomato", "diced"), ing(2, None, "green onion"), ing(1, "bunch", "coriander"),
    ing(1, None, "lime")],
    steps=["Chop everything and mix with the lime juice."])

lst = api.post(f"{api.shopping}/lists", json={"name": "Groceries"})
for q, u, f in [(1, "bunch", "scallion"), (2, "can", "garbanzo beans"), (1, "bunch", "cilantro"),
                (12, None, "egg"), (2, None, "milk")]:
    api.post(f"{api.shopping}/items", json={
        "shoppingListId": lst["id"], "quantity": q, "unitId": unit[u]["id"] if u else None,
        "foodId": food[f]["id"], "note": "", "isFood": True})
# For the reference regression test (units have the same merge path): a duplicate unit on
# another list.
pantry = api.post(f"{api.shopping}/lists", json={"name": "Pantry"})
api.post(f"{api.shopping}/items", json={
    "shoppingListId": pantry["id"], "quantity": 1, "unitId": unit["tin"]["id"],
    "foodId": food["tahini"]["id"], "note": "", "isFood": True})
print("taskseed: mealie-p1-bug-01 seeded")
