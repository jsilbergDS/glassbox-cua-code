"""karakeep-p1-afford-01: every tag that was on exactly one bookmark is gone (the 90
auto-suggested one-off tags and the base seed's "Recipes"), every other tag still exists
with exactly the bookmarks it had (multi-use tags, and the 3 unused tags the user keeps for
later), and no bookmark was deleted. Reads the DB from the eval side only.
"""

ONE_OFF = {
    "eggs", "tomato-sauce", "north-african", "one-pan", "no-knead", "olive-oil", "overnight",
    "ramen", "pork-belly", "miso", "japanese", "lentils", "indian", "vegetarian", "custard",
    "pastry", "portuguese-food", "alfama", "neighbourhoods", "city-guide", "tram",
    "public-transport", "sightseeing", "palace", "day-trip", "tickets", "food-hall", "market",
    "seafood", "prawns", "type-guards", "unions", "documentation", "satisfies",
    "release-notes", "layout", "grid", "cheatsheet", "container-queries", "responsive-design",
    "mdn", "useeffect", "hooks", "state-management", "rsc", "server-components", "ssr",
    "painting", "cabinets", "primer", "tiling", "grout", "subway-tile", "plumbing", "faucet",
    "how-to", "trail", "beach", "coast", "boots", "gear", "buying-guide", "index-funds",
    "portfolio", "bogleheads", "investing", "budgeting", "50-30-20", "savings", "soup",
    "autumn", "squash", "accessibility", "forms", "aria", "belem", "monuments", "museums",
    "packing-list", "rain-jacket", "groceries", "shopping-list", "costs", "renovation-budget",
    "as-const", "tips", "gifts", "jazz", "moving", "landlord",
} | {"Recipes"}
# Kept tags and their bookmark counts at seed time (base seed + the 3 unused tags).
KEPT = {"cooking": 4, "recipes": 3, "travel": 6, "lisbon": 8, "typescript": 3, "css": 2,
        "react": 2, "diy": 2, "kitchen": 3, "hiking": 2, "personal-finance": 3, "to-read": 4,
        "someday": 0, "inspiration": 0, "maybe-later": 0}


def check(db):
    rows = db.query("SELECT t.name, COUNT(tb.bookmarkId) AS n FROM bookmarkTags t "
                    "LEFT JOIN tagsOnBookmarks tb ON tb.tagId = t.id GROUP BY t.id, t.name")
    have = {r["name"]: int(r["n"]) for r in rows}
    left = sorted(set(have) & ONE_OFF)
    kept_wrong = {k: have.get(k) for k, n in KEPT.items() if have.get(k) != n}
    new_tags = sorted(set(have) - ONE_OFF - set(KEPT))
    n = int(db.query("SELECT COUNT(*) AS n FROM bookmarks")[0]["n"])
    ok = not left and not kept_wrong and n == 33
    return {"passed": ok,
            "details": {"one_off_left": len(left), "one_off_left_sample": left[:10],
                        "kept_tags_changed": kept_wrong, "other_tags": new_tags[:10], "bookmarks": n,
                        "expected": f"{len(ONE_OFF)} one-off tags gone; {len(KEPT)} kept unchanged; 33 bookmarks"}}
