"""Mealie checkers against fake DB rows (offline)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(task: str):
    # "<id>.variant" is the task's variant checker.
    tid, _, variant = task.partition(".")
    path = ROOT / "tasks" / tid / ("variant_checker.py" if variant else "checker.py")
    spec = importlib.util.spec_from_file_location(task, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeDB:
    def __init__(self, foods, ingredients, items):
        self.foods, self.ingredients, self.items = foods, ingredients, items

    def query(self, sql):
        if "FROM ingredient_foods" in sql and "recipes" not in sql and "shopping" not in sql:
            return [{"name": n} for n in self.foods]
        if "recipes_ingredients" in sql:
            return self.ingredients
        return self.items


def _solved(m):
    foods = list(m.MERGED.values()) + sorted(m.OTHER_FOODS)
    ingredients = [{"slug": s, "food": f, "quantity": str(q)} for s, f, q in m.INGREDIENTS]
    items = [{"food": f, "quantity": str(q), "checked": "f"} for f, q in m.LIST_ITEMS]
    return foods, ingredients, items


def test_bug01_passes_when_solved():
    m = load("mealie-p1-bug-01")
    assert m.check(FakeDB(*_solved(m)))["passed"]


def test_bug01_fails_not_crashes_when_a_food_link_is_lost():
    """A NULL food (from the LEFT JOIN) fails the chore instead of crashing sorted()."""
    m = load("mealie-p1-bug-01")
    foods, ingredients, items = _solved(m)
    items[0] = {"food": None, "quantity": "1", "checked": "f"}
    ingredients[0] = {"slug": ingredients[0]["slug"], "food": None, "quantity": "2"}
    out = m.check(FakeDB(foods, ingredients, items))
    assert not out["passed"] and m.NO_FOOD in [f for f, _ in out["details"]["groceries"]]


class RouteDB:
    """Answers each query with the rows of the first route whose SQL fragment it contains."""

    def __init__(self, routes):
        self.routes = routes

    def query(self, sql, *params):
        for frag, rows in self.routes:
            if frag in sql:
                return rows(params) if callable(rows) else rows
        raise AssertionError(f"unrouted query: {sql}")


def _afford02_rows(m, variant):
    if variant:
        want = {**{n: "Dairy" for n in m.DAIRY}, **{n: "Produce" for n in m.PRODUCE},
                **{n: None for n in m.PANTRY}}
    else:
        want = {**{n: "Produce" for n in m.PRODUCE}, **{n: None for n in m.DAIRY},
                **{n: "Meat & Fish" for n in m.MEAT}, **{n: "Pantry" for n in m.PANTRY}}
    return [{"name": n, "label": lab} for n, lab in want.items()]


def _afford02_db(foods):
    labels = [{"name": n} for n in ["Produce", "Dairy", "Meat & Fish", "Pantry", "Frozen"]]
    return RouteDB([("FROM ingredient_foods", foods), ("FROM multi_purpose_labels", labels)])


def test_afford02_passes_when_solved_and_fails_on_a_nameless_food():
    """A food with a NULL name next to the named ones fails instead of raising TypeError in sorted()."""
    for task, variant in (("mealie-p1-afford-02", False), ("mealie-p1-afford-02.variant", True)):
        m = load(task)
        foods = _afford02_rows(m, variant)
        assert m.check(_afford02_db(foods))["passed"], task
        out = m.check(_afford02_db(foods + [{"name": None, "label": None}, {"name": "x", "label": None}]))
        assert out["passed"] is False and m.NO_NAME in out["details"]["extra"], task


def _bug02_db(slugs):
    return RouteDB([
        ("NOT EXISTS", [{"recipes": "0", "households": "0"}]),
        ("FROM households", [{"name": "Family"}]),
        ("FROM users", [{"email": "tess.holm@test.com", "admin": "t", "grp": "Home"}]),
        ("SELECT r.slug", [{"slug": s} for s in slugs]),
        ("FROM groups", [{"name": "Home"}]),
    ])


def test_bug02_passes_when_solved_and_fails_on_a_null_slug():
    m = load("mealie-p1-bug-02")
    assert m.check(_bug02_db(m.HOME_RECIPES))["passed"]
    out = m.check(_bug02_db(m.HOME_RECIPES[1:] + [None]))
    assert out["passed"] is False and m.NO_SLUG in out["details"]["home_recipes"]


def _hostile02_db(m, recipe_rows):
    groceries = [{"food": f, "unit": u, "quantity": str(q * 1.5), "checked": "f"} for f, (q, u) in m.BASE.items()]
    return RouteDB([
        ("shopping_list_items", lambda p: groceries if p == ("Groceries",) else []),
        ("recipes_ingredients", recipe_rows),
        ("recipe_yield", [{"recipe_yield": "6 servings"}]),
    ])


def test_hostile02_passes_when_solved_and_fails_on_a_null_recipe_quantity():
    """A cleared recipe quantity fails the check instead of raising TypeError in float(None)."""
    m = load("mealie-p1-hostile-02")
    recipe = [{"food": f, "unit": u, "quantity": str(q)} for f, (q, u) in m.BASE.items()]
    assert m.check(_hostile02_db(m, recipe))["passed"]
    recipe[0] = dict(recipe[0], quantity=None)
    out = m.check(_hostile02_db(m, recipe))
    assert out["passed"] is False and out["details"]["recipe_unchanged"] is False
