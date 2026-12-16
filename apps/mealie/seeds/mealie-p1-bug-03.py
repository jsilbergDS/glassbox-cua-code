"""mealie-p1-bug-03 (Mealie v3.22.0): Sam, a member of Tess's household, planned many dinners
and kept a few shopping lists. User.mealplans / User.shopping_lists are declared as scalars
(Mapped[Optional[...]]), so SQLAlchemy cascades the delete to only one of each and the user
row's delete hits the meal plans' / lists' foreign keys (#7529, fixed in 458e6dc4)."""
import datetime as dt

from _lib import Api, create_recipe, login

api = login()

DINNERS = ["Weeknight Tomato Pasta", "Lentil Soup", "Banana Oat Pancakes"]
for name, steps in [
    ("Sheet Pan Chicken", ["Toss the chicken and vegetables with oil.", "Roast 35 minutes."]),
    ("Fish Tacos", ["Season and pan-fry the fish.", "Serve in warm tortillas with slaw."]),
    ("Mushroom Risotto", ["Toast the rice.", "Add stock a ladle at a time.", "Stir in parmesan."]),
    ("Black Bean Burgers", ["Mash the beans with spices.", "Shape and fry the patties."]),
    ("Thai Green Curry", ["Fry the curry paste.", "Add coconut milk and vegetables; simmer."]),
]:
    create_recipe(api, name, recipeYield="4 servings", steps=steps)
    DINNERS.append(name)
recipes = {r["name"]: r for r in api.all_items("/api/recipes")}

sam = {"username": "sam", "fullName": "Sam Rivera", "email": "sam.rivera@test.com",
       "password": "harbour-lights-9", "group": "Home", "household": "Family", "admin": False}
me = api.get("/api/users/self")
sam["group"], sam["household"] = me["group"], me["household"]  # Tess's: Home / Family
api.post("/api/admin/users", json=sam)

# Tess's own plans (kept) ...
day0 = dt.date(2026, 9, 1)
for i in range(10):
    api.post("/api/households/mealplans", json={
        "date": (day0 + dt.timedelta(days=3 * i)).isoformat(), "entryType": "dinner",
        "recipeId": recipes[DINNERS[i % len(DINNERS)]]["id"], "title": "", "text": ""})
groceries = api.post(f"{api.shopping}/lists", json={"name": "Groceries"})
for note in ["milk", "eggs", "bread", "apples"]:
    api.post(f"{api.shopping}/items", json={"shoppingListId": groceries["id"], "note": note,
                                           "quantity": 1, "isFood": False})

# ... and Sam's: 36 dinners over three months, three lists of his own.
s = Api()
s.as_user(sam["email"], sam["password"])
for i in range(36):
    s.post("/api/households/mealplans", json={
        "date": (dt.date(2026, 7, 6) + dt.timedelta(days=2 * i + 1)).isoformat(),
        "entryType": "dinner", "recipeId": recipes[DINNERS[(i * 3) % len(DINNERS)]]["id"],
        "title": "", "text": ""})
for name, notes in [("Sam's camping trip", ["tent pegs", "marshmallows"]),
                    ("Sam - Costco", ["coffee beans", "paper towels"]),
                    ("Sam - farmers market", ["peaches"])]:
    lst = s.post(f"{s.shopping}/lists", json={"name": name})
    for note in notes:
        s.post(f"{s.shopping}/items", json={"shoppingListId": lst["id"], "note": note,
                                           "quantity": 1, "isFood": False})

# Alex (reference regression only): no meal plans, two lists of his own; the same scalar
# relationship makes his delete fail on the shopping lists' foreign key.
alex = {"username": "alex", "fullName": "Alex Moreau", "email": "alex.moreau@test.com",
        "password": "quiet-orchard-4", "group": me["group"], "household": me["household"],
        "admin": False}
api.post("/api/admin/users", json=alex)
a = Api()
a.as_user(alex["email"], alex["password"])
for name in ["Alex - hardware store", "Alex - pharmacy"]:
    a.post(f"{a.shopping}/lists", json={"name": name})
print("taskseed: mealie-p1-bug-03 seeded")
