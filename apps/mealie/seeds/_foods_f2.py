"""Food lists for mealie-p1-afford-02 and its variant (imported by both seeds)."""
PRODUCE = ["apple", "banana", "orange", "lemon", "lime", "pear", "peach", "plum", "cherry", "grape",
           "strawberry", "blueberry", "raspberry", "mango", "pineapple", "kiwi", "watermelon",
           "avocado", "tomato", "cucumber", "carrot", "potato", "sweet potato", "onion", "red onion",
           "garlic", "celery", "broccoli", "cauliflower", "spinach", "kale", "lettuce", "cabbage",
           "zucchini", "eggplant", "bell pepper", "mushroom", "asparagus", "green beans", "leek"]
DAIRY = ["milk", "butter", "cheddar", "parmesan", "mozzarella", "feta", "gouda", "brie", "ricotta",
         "cream cheese", "sour cream", "heavy cream", "yogurt", "greek yogurt", "buttermilk",
         "mascarpone", "cottage cheese", "condensed milk", "evaporated milk", "goat cheese",
         "blue cheese", "swiss cheese", "half-and-half", "whipped cream", "ghee"]
MEAT = ["chicken breast", "ground beef", "bacon", "salmon", "shrimp", "pork chop", "sausage", "egg"]
PANTRY = ["flour", "sugar", "brown sugar", "rice", "pasta", "oats", "bread", "olive oil",
          "vegetable oil", "vinegar", "soy sauce", "ketchup", "mustard", "mayonnaise", "honey",
          "salt", "black pepper", "cinnamon", "cumin", "paprika", "baking powder", "baking soda",
          "chocolate chips", "peanut butter", "coffee", "tea", "chicken stock", "canned tuna"]
LABELS = ["Produce", "Dairy", "Meat & Fish", "Pantry", "Frozen"]


def seed(api, foods_by_label):
    """Create the labels, then each food with the given label name (None = no label)."""
    label = {n: api.post("/api/groups/labels", json={"name": n, "color": "#959595"}) for n in LABELS}
    for name, lab in foods_by_label:
        api.post("/api/foods", json={"name": name, "labelId": label[lab]["id"] if lab else None})
