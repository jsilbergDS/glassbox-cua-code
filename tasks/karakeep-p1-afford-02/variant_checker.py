"""Variant of karakeep-p1-afford-02 (the same chore on other records, used in task validation): every
saved Hollow Oak post now points at hollowoak.garden (same path), none still points at
hollowoakgarden.blogspot.com, and each post kept what the user had on it: shown title, tags, lists,
note, favorite. Editing the URL in place keeps the bookmark; deleting and re-adding it (the only GUI
way at the pinned version) also passes if all of that was restored by hand. Base data is untouched.
Reads the DB from the eval side only; ignores crawl/tagging status columns (the workers set them)."""
import re

OLD_HOST, NEW_HOST = "hollowoakgarden.blogspot.com", "hollowoak.garden"
# path -> (title, tags, lists, note, favorited); from apps/karakeep/seeds/karakeep-p1-afford-02.variant.ts
POSTS = {
    "2026/03/building-raised-beds.html": ("Building Raised Beds from Larch", {"diy"}, set(), "Larch from the yard on Rua Nova.", True),
    "2026/04/hot-composting.html": ("Hot Composting in 18 Days", {"diy", "to-read"}, set(), "", False),
    "2026/05/tomato-cordons.html": ("Growing Tomatoes as Cordons", {"to-read"}, {"l-weekend-cooking"}, "", False),
    "2026/06/wildflower-meadow.html": ("Turning a Lawn into a Wildflower Meadow", {"hiking"}, set(), "", False),
}
OTHER_BOOKMARKS = 33
BASE_LISTS = {
    "l-weekend-cooking": {"b-shakshuka", "b-focaccia", "b-dal", "b-pasteis"},
    "l-lisbon-trip": {"b-lisbon-guide", "b-tram28", "b-sintra", "b-hike-rota", "n-packing"},
    "l-lisbon-food": {"b-pasteis", "b-time-out-market", "b-cervejaria"},
    "l-frontend-reading": {"b-ts-handbook", "b-ts-satisfies", "b-css-grid", "b-react-effects"},
    "l-kitchen-reno": {"b-cabinets", "b-backsplash", "n-reno-budget"},
}
URL_RE = re.compile(r"^https?://(?:www\.)?([^/]+)/(.*?)/?$")


def check(db):
    rows = db.query("SELECT b.id, b.title AS own, b.note, b.favourited, l.title AS crawled, l.url "
                    "FROM bookmarks b LEFT JOIN bookmarkLinks l ON l.id = b.id")
    tags, lists = {}, {}
    for r in db.query("SELECT tb.bookmarkId, t.name FROM tagsOnBookmarks tb "
                      "JOIN bookmarkTags t ON t.id = tb.tagId"):
        tags.setdefault(r["bookmarkId"], set()).add(r["name"])
    for r in db.query("SELECT bookmarkId, listId FROM bookmarksInLists"):
        lists.setdefault(r["bookmarkId"], set()).add(r["listId"])
    found, old_left, problems = {}, [], {}
    for r in rows:
        m = URL_RE.match(r["url"] or "")
        if not m:
            continue
        host, path = m.group(1).lower(), m.group(2)
        if host == OLD_HOST:
            old_left.append(path)
        elif host == NEW_HOST and path in POSTS:
            found.setdefault(path, []).append(r)
    for path, (title, want_tags, want_lists, note, fav) in POSTS.items():
        hits = found.get(path, [])
        if len(hits) != 1:
            problems[path] = f"{len(hits)} bookmarks at the new address"
            continue
        r = hits[0]
        shown = (r["own"] or "").strip() or (r["crawled"] or "")
        got = {"title": shown, "tags": tags.get(r["id"], set()), "lists": lists.get(r["id"], set()),
               "note": (r["note"] or "").strip(), "fav": r["favourited"] in ("1", "true")}
        want = {"title": title, "tags": want_tags, "lists": want_lists, "note": note, "fav": fav}
        diff = {k: f"{sorted(got[k]) if isinstance(got[k], set) else got[k]!r}" for k in want if got[k] != want[k]}
        if diff:
            problems[path] = diff
    def host(r):
        m = URL_RE.match(r["url"] or "")
        return m.group(1).lower() if m else None
    cc_ids = {r["id"] for hits in found.values() for r in hits}
    blog_ids = {r["id"] for r in rows if host(r) in (OLD_HOST, NEW_HOST)}
    base_changed = sorted(l for l, want in BASE_LISTS.items()
                          if {b for b, ls in lists.items() if l in ls and b not in blog_ids} != want)
    n_other = sum(1 for r in rows if r["id"] not in blog_ids)
    ok = not problems and not old_left and not base_changed and n_other == OTHER_BOOKMARKS
    return {"passed": ok,
            "details": {"problems": problems, "still_old_address": old_left,
                        "base_lists_changed": base_changed, "other_bookmarks": n_other,
                        "kept_ids": sorted(i for i in cc_ids if i.startswith("b-ho-")),
                        "expected": "4 posts at hollowoak.garden with title/tags/lists/note/fav kept"}}
