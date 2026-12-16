"""mealie-p1-afford-01 (Mealie v1.1.1): the German food list was loaded by mistake with
Mealie's own seeder (Data Management > Foods > Seed, de-DE). Foods can only be deleted one at a
time (no bulk actions on that page until 52c58e1d)."""
from _lib import login

api = login()
api.post("/api/groups/seeders/foods", json={"locale": "de-DE"})
n = len(api.all_items("/api/foods"))
print(f"taskseed: mealie-p1-afford-01 seeded ({n} foods)")
