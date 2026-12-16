"""mealie-p1-afford-02 variant: 25 dairy foods with no label among produce (already labeled
Produce) and pantry foods; the variant's request labels the dairy foods "Dairy"."""
import random

from _foods_f2 import DAIRY, PANTRY, PRODUCE, seed
from _lib import login

api = login()
foods = ([(n, None) for n in DAIRY] + [(n, "Produce") for n in PRODUCE[:20]]
         + [(n, None) for n in PANTRY[:20]])
random.Random(11).shuffle(foods)
seed(api, foods)
print(f"taskseed: mealie-p1-afford-02.variant seeded ({len(foods)} foods)")
