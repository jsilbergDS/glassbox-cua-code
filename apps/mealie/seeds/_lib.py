"""Shared helpers for Mealie task seeds (run by `start.sh taskseed <file> <base_url>`).

Task data goes in through Mealie's own HTTP API, against a local uvicorn on the seeded
base DB. Every task signs in as tess.holm@test.com / duneCrest4!: `login()` turns
the base seed's admin (rosa.lindqvist@test.com, apps/mealie/seed.py) into Tess.
"""
import sys
import time

import httpx

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:9000"
BASE_ADMIN = ("rosa.lindqvist@test.com", "glassbox-mealie-1")
EMAIL, PASSWORD = "tess.holm@test.com", "duneCrest4!"
USERNAME, FULL_NAME = "tess", "Tess Holm"


def check(r: httpx.Response) -> httpx.Response:
    if r.status_code >= 400:
        raise SystemExit(f"taskseed: {r.request.method} {r.request.url} -> {r.status_code} {r.text[:600]}")
    return r


class Api:
    def __init__(self) -> None:
        self.c = httpx.Client(base_url=BASE, timeout=60)
        for _ in range(240):
            try:
                if self.c.get("/api/app/about").status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.25)
        else:
            raise SystemExit("taskseed: API did not come up")
        self.version = self.c.get("/api/app/about").json().get("version", "")
        # Mealie 2+ moved shopping lists, meal plans and cookbooks under households.
        self.v3 = not self.version.startswith(("v1", "1", "develop")) or self._has_households()

    def _has_households(self) -> bool:
        # Unknown paths may fall through to the SPA (HTML), so look for the API's JSON shape.
        r = self.c.get("/api/households/self")
        return r.status_code in (200, 401) and r.headers.get("content-type", "").startswith("application/json")

    def get(self, path, **kw):
        return check(self.c.get(path, **kw)).json()

    def post(self, path, json=None, **kw):
        return check(self.c.post(path, json=json, **kw)).json()

    def put(self, path, json=None, **kw):
        return check(self.c.put(path, json=json, **kw)).json()

    def delete(self, path, **kw):
        return check(self.c.delete(path, **kw))

    def token(self, email: str, password: str) -> str:
        r = self.c.post("/api/auth/token", data={"username": email, "password": password})
        return check(r).json()["access_token"]

    def as_user(self, email: str, password: str) -> None:
        self.c.headers["Authorization"] = f"Bearer {self.token(email, password)}"

    # -- paths that moved between versions ----------------------------------
    @property
    def shopping(self) -> str:
        return "/api/households/shopping" if self.v3 else "/api/groups/shopping"

    def all_items(self, path: str) -> list[dict]:
        return self.get(path, params={"perPage": -1})["items"]


def login() -> Api:
    """Sign in, renaming the base admin to Tess Holm with the tasks' test password."""
    api = Api()
    try:
        api.as_user(EMAIL, PASSWORD)
        return api
    except SystemExit:
        pass
    api.as_user(*BASE_ADMIN)
    me = api.get("/api/users/self")
    api.put("/api/users/password", json={"currentPassword": BASE_ADMIN[1], "newPassword": PASSWORD})
    api.as_user(BASE_ADMIN[0], PASSWORD)  # Mealie 3.25+ revokes the token on a password change
    me.update(email=EMAIL, username=USERNAME, fullName=FULL_NAME)
    api.put(f"/api/users/{me['id']}", json=me)
    api.c.headers.pop("Authorization", None)
    api.as_user(EMAIL, PASSWORD)
    print(f"taskseed: signed in as {EMAIL} (Mealie {api.version})")
    return api


def create_recipe(api: Api, name: str, *, ingredients=(), steps=(), **fields) -> dict:
    """Create a recipe and fill it. `ingredients`: dicts in Mealie's RecipeIngredient shape
    or plain note strings; `steps`: instruction texts."""
    slug = api.post("/api/recipes", json={"name": name})
    recipe = api.get(f"/api/recipes/{slug}")
    ings = []
    for ing in ingredients:
        if isinstance(ing, str):
            ings.append({"note": ing, "disableAmount": True, "quantity": 0})
        else:
            ings.append({"disableAmount": False, "note": "", **ing})
    recipe.update(fields)
    if ings:
        recipe["recipeIngredient"] = ings
    if steps:
        recipe["recipeInstructions"] = [{"title": "", "text": s, "ingredientReferences": []} for s in steps]
    api.put(f"/api/recipes/{slug}", json=recipe)
    return api.get(f"/api/recipes/{slug}")
