"""Base seed for versioned Mealie bases (apps/mealie/build_snapshot.sh with GB_SNAP_NAME).

Same data as apps/mealie/seed.py; the only change is signing in again after the password
change, since Mealie 3.25+ revokes the session token when the password changes.

Base seed for Mealie, run by `start.sh seed` against a local uvicorn (through the API).

Mealie's init_db creates the default admin changeme@example.com / MyPassword (both in the
repo, and the login page advertises them while that email exists). We rename that admin and
give it a test password, so the repo defaults don't work, then add a few recipes.
SWEeper's task data (recipes with notes for the delete-all-notes bug) is left out.
"""
import sys
import time

import httpx

BASE = sys.argv[1].rstrip("/")
ADMIN_EMAIL = "rosa.lindqvist@test.com"
ADMIN_USERNAME = "rosa"
ADMIN_NAME = "Rosa Lindqvist"
ADMIN_PASSWORD = "glassbox-mealie-1"

RECIPES = [
    {
        "name": "Weeknight Tomato Pasta",
        "description": "A quick pasta with a garlicky tomato sauce.",
        "recipeYield": "4 servings",
        "totalTime": "30 minutes",
        "ingredients": ["400 g spaghetti", "2 tbsp olive oil", "3 cloves garlic, sliced",
                        "1 can (400 g) crushed tomatoes", "1 tsp salt", "Fresh basil"],
        "steps": ["Boil the spaghetti in salted water until al dente.",
                  "Warm the oil and gently fry the garlic for 1 minute.",
                  "Add the tomatoes and salt; simmer for 10 minutes.",
                  "Toss the drained pasta with the sauce and top with basil."],
    },
    {
        "name": "Banana Oat Pancakes",
        "description": "Fluffy pancakes sweetened with ripe banana.",
        "recipeYield": "8 pancakes",
        "totalTime": "20 minutes",
        "ingredients": ["1 ripe banana", "2 eggs", "100 g rolled oats", "150 ml milk",
                        "1 tsp baking powder", "Pinch of cinnamon"],
        "steps": ["Blend all ingredients until smooth.",
                  "Rest the batter for 5 minutes.",
                  "Cook small rounds in a buttered pan, 2 minutes per side."],
    },
    {
        "name": "Lentil Soup",
        "description": "A hearty red lentil soup with cumin.",
        "recipeYield": "6 servings",
        "totalTime": "45 minutes",
        "ingredients": ["250 g red lentils", "1 onion, diced", "2 carrots, diced",
                        "1 tsp ground cumin", "1.5 l vegetable stock", "Juice of 1 lemon"],
        "steps": ["Soften the onion and carrots in a little oil.",
                  "Add the cumin, lentils and stock; simmer for 25 minutes.",
                  "Blend partly, then season and finish with lemon juice."],
    },
]


def wait_up(client: httpx.Client) -> None:
    for _ in range(240):
        try:
            if client.get("/api/app/about").status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise SystemExit("seed: API did not come up")


def check(r: httpx.Response) -> httpx.Response:
    if r.status_code >= 400:
        raise SystemExit(f"seed: {r.request.method} {r.request.url} -> {r.status_code} {r.text}")
    return r


def main() -> None:
    c = httpx.Client(base_url=BASE, timeout=30)
    wait_up(c)
    tok = check(c.post("/api/auth/token",
                       data={"username": "changeme@example.com", "password": "MyPassword"})).json()
    c.headers["Authorization"] = f"Bearer {tok['access_token']}"

    me = check(c.get("/api/users/self")).json()
    check(c.put("/api/users/password",
                json={"currentPassword": "MyPassword", "newPassword": ADMIN_PASSWORD}))
    tok = check(c.post("/api/auth/token",
                       data={"username": "changeme@example.com", "password": ADMIN_PASSWORD})).json()
    c.headers["Authorization"] = f"Bearer {tok['access_token']}"
    me.update(email=ADMIN_EMAIL, username=ADMIN_USERNAME, fullName=ADMIN_NAME)
    check(c.put(f"/api/users/{me['id']}", json=me))

    # Log in again with the new identity (also proves the defaults are gone).
    c.headers.pop("Authorization")
    if c.post("/api/auth/token", data={"username": "changeme@example.com",
                                       "password": "MyPassword"}).status_code < 400:
        raise SystemExit("seed: default credentials still work")
    tok = check(c.post("/api/auth/token",
                       data={"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD})).json()
    c.headers["Authorization"] = f"Bearer {tok['access_token']}"

    for spec in RECIPES:
        slug = check(c.post("/api/recipes", json={"name": spec["name"]})).json()
        recipe = check(c.get(f"/api/recipes/{slug}")).json()
        recipe.update(
            description=spec["description"],
            recipeYield=spec["recipeYield"],
            totalTime=spec["totalTime"],
            recipeIngredient=[{"note": n, "disableAmount": True, "quantity": 0}
                              for n in spec["ingredients"]],
            recipeInstructions=[{"title": "", "text": s} for s in spec["steps"]],
        )
        check(c.put(f"/api/recipes/{slug}", json=recipe))
        print(f"seed: recipe {slug}")
    print(f"seed: admin {ADMIN_EMAIL}")


if __name__ == "__main__":
    main()
