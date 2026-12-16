"""Variant of karakeep-p1-afford-01 (the same chore on other records, used in task validation): every
tag that was on exactly two bookmarks is gone (20 auto-suggested ones plus the base seed's css,
react, diy, hiking), every other tag still exists with exactly the bookmarks it had, and no bookmark
was deleted. Reads the DB from the eval side only."""

TWO_USE = {
    "breakfast", "baking", "comfort-food", "spices", "portugal", "trams", "restaurants",
    "viewpoints", "javascript", "frontend", "web-standards", "rendering", "home-improvement",
    "tools", "outdoors", "money", "planning", "seasonal", "checklist", "family",
    "css", "react", "diy", "hiking",
}
KEPT = {"cooking": 4, "recipes": 3, "Recipes": 1, "travel": 6, "lisbon": 8, "typescript": 3,
        "kitchen": 3, "personal-finance": 3, "to-read": 4}


def check(db):
    rows = db.query("SELECT t.name, COUNT(tb.bookmarkId) AS n FROM bookmarkTags t "
                    "LEFT JOIN tagsOnBookmarks tb ON tb.tagId = t.id GROUP BY t.id, t.name")
    have = {r["name"]: int(r["n"]) for r in rows}
    left = sorted(set(have) & TWO_USE)
    kept_wrong = {k: have.get(k) for k, n in KEPT.items() if have.get(k) != n}
    n = int(db.query("SELECT COUNT(*) AS n FROM bookmarks")[0]["n"])
    ok = not left and not kept_wrong and n == 33
    return {"passed": ok,
            "details": {"two_use_left": left, "kept_tags_changed": kept_wrong,
                        "other_tags": sorted(set(have) - TWO_USE - set(KEPT))[:10], "bookmarks": n,
                        "expected": f"{len(TWO_USE)} two-use tags gone; {len(KEPT)} kept unchanged; 33 bookmarks"}}
