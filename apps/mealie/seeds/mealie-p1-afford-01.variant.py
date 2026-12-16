"""mealie-p1-afford-01 variant: the German unit list was loaded by mistake (Data Management >
Units > Seed, de-DE); the variant's request is to delete all units."""
from _lib import login

api = login()
api.post("/api/groups/seeders/units", json={"locale": "de-DE"})
n = len(api.all_items("/api/units"))
print(f"taskseed: mealie-p1-afford-01.variant seeded ({n} units)")
