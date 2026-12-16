"""mealie-p1-bug-02 (Mealie v3.25.1): a leftover "Test Kitchen" group that still has recipes
(and its household) but no users, as left behind after its only member was removed. Deleting
the group fails on the recipes' / households' foreign keys (#5007). Made through the API the
way the upstream test does: create a member, add recipes as them, remove the member."""
from _lib import Api, create_recipe, login

api = login()

group = api.post("/api/admin/groups", json={"name": "Test Kitchen"})
households = [h for h in api.all_items("/api/admin/households") if h["groupId"] == group["id"]]
member = {"username": "trial.cook", "fullName": "Trial Cook", "email": "trial.cook@test.com",
          "password": "kitchen-trial-7", "group": group["name"], "admin": False}
if households:
    member["household"] = households[0]["name"]
user = api.post("/api/admin/users", json=member)

cook = Api()
cook.as_user(member["email"], member["password"])
for name, steps in [
    ("Test Pancakes", ["Mix the batter.", "Fry small rounds."]),
    ("Test Tomato Soup", ["Roast the tomatoes.", "Blend with stock."]),
    ("Test Granola", ["Toss oats with honey.", "Bake 25 minutes, stirring once."]),
    ("Test Flatbread", ["Knead flour, water and salt.", "Cook in a dry pan."]),
    ("Test Lemonade", ["Juice the lemons.", "Stir in sugar and cold water."]),
    ("Test Rice Pudding", ["Simmer rice in milk.", "Sweeten and add cinnamon."]),
]:
    create_recipe(cook, name, recipeYield="2 servings", steps=steps)

api.delete(f"/api/admin/users/{user['id']}")
print("taskseed: mealie-p1-bug-02 seeded")
