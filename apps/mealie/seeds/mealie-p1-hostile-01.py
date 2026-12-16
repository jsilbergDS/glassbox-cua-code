"""mealie-p1-hostile-01 (Mealie v1.2.0): six long baking recipes (tagged Baking) and two
others. Adding a first step means adding a step (it lands at the bottom) and dragging it
up past 12-16 steps: the step menu has no move-to-top (e6aadc49) and no insert-above
(20b1b3de) at this version. The recipe JSON editor is a real, if awkward, GUI alternative."""
from _lib import create_recipe, login

api = login()
baking = api.post("/api/organizers/tags", json={"name": "Baking"})
dinner = api.post("/api/organizers/tags", json={"name": "Dinner"})

BAKING = {
    "Sourdough Sandwich Loaf": [
        "Feed the starter the night before so it is active and bubbly.",
        "Mix the flour and water and leave to rest for 30 minutes.",
        "Add the starter and salt and squeeze them through the dough.",
        "Knead for 8 minutes until smooth.",
        "Cover and leave to rise for 2 hours.",
        "Stretch and fold the dough every 30 minutes during the rise.",
        "Tip the dough onto a floured surface.",
        "Shape into a tight log.",
        "Place seam-side down in a greased loaf tin.",
        "Cover and prove until risen just above the rim.",
        "Brush the top with milk.",
        "Bake for 40 minutes until deep golden.",
        "Turn out and tap the base; it should sound hollow.",
        "Cool on a rack for at least an hour before slicing.",
    ],
    "Lemon Drizzle Cake": [
        "Grease a loaf tin and line it with baking paper.",
        "Beat the butter and sugar until pale and fluffy.",
        "Beat in the eggs one at a time.",
        "Zest the lemons into the batter.",
        "Fold in the flour and baking powder.",
        "Stir in the milk to loosen the batter.",
        "Spoon the batter into the tin and level the top.",
        "Bake for 45 minutes until a skewer comes out clean.",
        "Meanwhile mix the lemon juice with the icing sugar.",
        "Prick the warm cake all over with a skewer.",
        "Pour the drizzle over the cake.",
        "Leave in the tin until completely cool.",
        "Lift out and slice.",
    ],
    "Chocolate Chip Cookies": [
        "Line two baking trays with baking paper.",
        "Melt the butter and let it cool slightly.",
        "Whisk the butter with both sugars.",
        "Beat in the egg and vanilla.",
        "Sift in the flour, baking soda and salt.",
        "Stir until just combined.",
        "Fold in the chocolate chips.",
        "Chill the dough for 30 minutes.",
        "Roll into balls the size of a walnut.",
        "Space them well apart on the trays.",
        "Bake for 10 to 12 minutes until the edges are golden.",
        "Leave on the trays for 5 minutes.",
        "Move to a rack to cool.",
    ],
    "Blueberry Muffins": [
        "Line a 12-hole muffin tin with paper cases.",
        "Mix the flour, sugar, baking powder and salt in a bowl.",
        "Whisk the oil, eggs and milk in a jug.",
        "Pour the wet ingredients into the dry.",
        "Stir briefly; a few lumps are fine.",
        "Toss the blueberries in a spoonful of flour.",
        "Fold the blueberries into the batter.",
        "Fill the cases three-quarters full.",
        "Sprinkle the tops with demerara sugar.",
        "Bake for 20 to 25 minutes until risen and golden.",
        "Check with a skewer.",
        "Cool in the tin for 5 minutes.",
        "Finish cooling on a rack.",
    ],
    "Apple Crumble": [
        "Butter a medium baking dish.",
        "Peel and core the apples.",
        "Cut the apples into chunks.",
        "Toss the apples with sugar, cinnamon and lemon juice.",
        "Spread the apples in the dish.",
        "Rub the butter into the flour until it looks like breadcrumbs.",
        "Stir in the oats and brown sugar.",
        "Squeeze a few handfuls to make clumps.",
        "Scatter the crumble over the apples.",
        "Bake for 35 to 40 minutes until bubbling.",
        "Rest for 10 minutes.",
        "Serve with custard or cream.",
    ],
    "Cheese Scones": [
        "Dust a baking tray with flour.",
        "Mix the flour, baking powder, mustard powder and salt.",
        "Rub in the cold butter.",
        "Stir in most of the grated cheese.",
        "Make a well and pour in the milk.",
        "Bring together into a soft dough with a knife.",
        "Turn out and pat to 3 cm thick.",
        "Cut out rounds with a floured cutter.",
        "Re-roll the trimmings once.",
        "Place on the tray.",
        "Brush the tops with milk.",
        "Sprinkle with the rest of the cheese.",
        "Bake for 12 to 15 minutes until risen and golden.",
        "Cool slightly on a rack and serve warm.",
        "Split and butter to serve.",
        "Store any leftovers in a tin for up to 2 days.",
    ],
}
OTHER = {
    "Weeknight Stir-Fry": ["Slice the vegetables.", "Fry the chicken until browned.",
                           "Add the vegetables and toss for 3 minutes.",
                           "Pour in the sauce and serve with rice."],
    "Green Salad": ["Wash and dry the leaves.", "Whisk the dressing.",
                    "Toss just before serving."],
}

for name, steps in BAKING.items():
    r = create_recipe(api, name, recipeYield="1 batch", steps=steps,
                      ingredients=["see method"])
    r["tags"] = [baking]
    api.put(f"/api/recipes/{r['slug']}", json=r)
for name, steps in OTHER.items():
    r = create_recipe(api, name, recipeYield="2 servings", steps=steps, ingredients=["see method"])
    r["tags"] = [dinner]
    api.put(f"/api/recipes/{r['slug']}", json=r)
print("taskseed: mealie-p1-hostile-01 seeded")
