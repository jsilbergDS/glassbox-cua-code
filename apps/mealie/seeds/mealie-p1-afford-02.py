"""mealie-p1-afford-02 (Mealie v1.9.0): 40 fruits and vegetables with no label among 61 other
foods (meat/fish and pantry items already labeled, dairy not). Labels can only be set one
food at a time (edit > label > save) until adab5966 added "Assign Label" as a bulk action."""
import random

from _foods_f2 import DAIRY, MEAT, PANTRY, PRODUCE, seed
from _lib import login

api = login()
foods = ([(n, None) for n in PRODUCE] + [(n, None) for n in DAIRY[:13]]
         + [(n, "Meat & Fish") for n in MEAT] + [(n, "Pantry") for n in PANTRY] + [])
random.Random(7).shuffle(foods)
seed(api, foods)
print(f"taskseed: mealie-p1-afford-02 seeded ({len(foods)} foods)")
