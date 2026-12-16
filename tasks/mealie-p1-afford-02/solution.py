"""Scripted GUI path without the bulk action: Data Management > Foods, Rows per page > All,
then for each fruit/vegetable: edit > Food Label > Produce > Save (4 actions, 40 foods)."""
from _mealie import login, set_food_label, show_all_rows, visit

PRODUCE = ["apple", "banana", "orange", "lemon", "lime", "pear", "peach", "plum", "cherry", "grape",
           "strawberry", "blueberry", "raspberry", "mango", "pineapple", "kiwi", "watermelon",
           "avocado", "tomato", "cucumber", "carrot", "potato", "sweet potato", "onion", "red onion",
           "garlic", "celery", "broccoli", "cauliflower", "spinach", "kale", "lettuce", "cabbage",
           "zucchini", "eggplant", "bell pepper", "mushroom", "asparagus", "green beans", "leek"]


def solve(ui):
    login(ui)
    visit(ui, "/group/data/foods", ready="table tbody tr:has(button)", ms=1000)
    show_all_rows(ui)
    for food in PRODUCE:
        set_food_label(ui, food, "Produce")
    return f"labeled {len(PRODUCE)} foods one by one"
