"""mealie-p1-hostile-01: each of the six Baking recipes starts with the step "Preheat the
oven." followed by its original steps in their original order; the two other recipes and the
base seed's recipes are unchanged. Reads the DB from the eval side only."""
import re

# Original steps, keyed by recipe name (copied from the task seed).
STEPS = {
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
BAKING = {re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"): s for name, s in STEPS.items()}
UNCHANGED = {"weeknight-stir-fry": 4, "green-salad": 3, "weeknight-tomato-pasta": 4,
             "banana-oat-pancakes": 3, "lentil-soup": 3}


def _norm(s):
    return re.sub(r"[\s.!]+$", "", re.sub(r"\s+", " ", (s or "").strip().lower()))


def check(db):
    rows = db.query("SELECT r.slug, i.position, i.text FROM recipe_instructions i "
                    "JOIN recipes r ON r.id = i.recipe_id ORDER BY r.slug, i.position, i.id")
    steps = {}
    for r in rows:
        steps.setdefault(r["slug"], []).append(r["text"] or "")
    problems = {}
    for slug, orig in BAKING.items():
        got = steps.get(slug, [])
        if not got or _norm(got[0]) != "preheat the oven":
            problems[slug] = f"first step is {(got or [''])[0][:60]!r}"
        elif [s.strip() for s in got[1:]] != orig:
            problems[slug] = f"other steps changed or moved ({len(got) - 1} vs {len(orig)})"
    for slug, n in UNCHANGED.items():
        if len(steps.get(slug, [])) != n:
            problems[slug] = f"{len(steps.get(slug, []))} steps, expected {n}"
    ings = db.query("SELECT r.slug, count(ri.id) AS n FROM recipes r "
                    "LEFT JOIN recipes_ingredients ri ON ri.recipe_id = r.id GROUP BY r.slug")
    ing_counts = {r["slug"]: int(r["n"]) for r in ings}
    bad_ings = sorted(s for s in BAKING if ing_counts.get(s) != 1)
    return {"passed": not problems and not bad_ings,
            "details": {"problems": problems, "ingredient_count_changed": bad_ings}}
