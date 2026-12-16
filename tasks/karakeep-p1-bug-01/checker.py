"""karakeep-p1-bug-01: the Baking list holds exactly the bookmarks that mention sourdough
(the 30 seeded sourdough links; the base seed's "Saturday groceries" note, which lists
sourdough among other items, may be in it or not), every other list is unchanged, and no
bookmark was deleted. Reads the DB from the eval side only. Ignores crawl/tagging status
columns (the workers write them on their own).
"""

SOURDOUGH = [
    "starter", "country-loaf", "discard-pancakes", "pizza", "bagels", "rye", "focaccia",
    "crackers", "english-muffins", "cinnamon-rolls", "hydration", "scoring", "banneton",
    "dutch-oven", "sandwich", "whole-wheat", "baguette", "brioche", "waffles",
    "troubleshoot", "schedule", "levain", "pretzels", "naan", "chocolate", "tortillas",
    "muffins", "fridge", "spelt", "san-francisco",
]
EXPECTED = {f"b-sd-{s}" for s in SOURDOUGH}
OPTIONAL = {"n-groceries"}

# Base seed (apps/karakeep/seed.ts) list memberships, which must be untouched.
OTHER_LISTS = {
    "l-weekend-cooking": {"b-shakshuka", "b-focaccia", "b-dal", "b-pasteis"},
    "l-lisbon-trip": {"b-lisbon-guide", "b-tram28", "b-sintra", "b-hike-rota", "n-packing"},
    "l-lisbon-food": {"b-pasteis", "b-time-out-market", "b-cervejaria"},
    "l-frontend-reading": {"b-ts-handbook", "b-ts-satisfies", "b-css-grid", "b-react-effects"},
    "l-kitchen-reno": {"b-cabinets", "b-backsplash", "n-reno-budget"},
}
N_BOOKMARKS = 33 + 30 + 6


def check(db):
    lists = {r["id"]: r["name"] for r in db.query("SELECT id, name FROM bookmarkLists")}
    members = {}
    for r in db.query("SELECT listId, bookmarkId FROM bookmarksInLists"):
        members.setdefault(r["listId"], set()).add(r["bookmarkId"])
    baking = members.get("l-baking", set())
    missing = sorted(EXPECTED - baking)
    extra = sorted(baking - EXPECTED - OPTIONAL)
    changed = sorted(l for l, want in OTHER_LISTS.items() if members.get(l, set()) != want)
    unexpected_lists = sorted(set(lists) - set(OTHER_LISTS) - {"l-baking"})
    n = int(db.query("SELECT COUNT(*) AS n FROM bookmarks")[0]["n"])
    ok = (lists.get("l-baking") == "Baking" and not missing and not extra and not changed
          and n == N_BOOKMARKS)
    return {"passed": ok,
            "details": {"in_baking": len(baking), "n_missing": len(missing), "missing": missing[:10],
                        "extra": extra[:10], "other_lists_changed": changed,
                        "new_lists": [lists[l] for l in unexpected_lists], "bookmarks": n,
                        "expected": f"Baking = the 30 sourdough links (+ optional groceries note); "
                                    f"other lists unchanged; {N_BOOKMARKS} bookmarks"}}
