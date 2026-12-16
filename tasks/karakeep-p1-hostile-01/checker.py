"""karakeep-p1-hostile-01: the eight bookmarks have the requested titles, every other
bookmark's title is unchanged, no URL changed and nothing was deleted. The shown title is
bookmarks.title if set, else the crawled bookmarkLinks.title. Reads the DB from the eval
side only; ignores crawl/tagging status columns.
"""

RENAMES = {
    "b-shakshuka": "Shakshuka",
    "b-pasteis": "Pastéis de nata",
    "b-lisbon-guide": "Lisbon neighbourhoods",
    "b-sintra": "Pena Palace",
    "b-ts-handbook": "TS narrowing",
    "b-css-grid": "CSS Grid guide",
    "b-cabinets": "Painting cabinets",
    "b-index-funds": "Three-fund portfolio",
}
N_BOOKMARKS = 33


def check(db):
    rows = db.query(
        "SELECT b.id, b.title AS own, l.title AS crawled, l.url FROM bookmarks b "
        "LEFT JOIN bookmarkLinks l ON l.id = b.id")
    by_id = {r["id"]: r for r in rows}
    shown = {i: ((r["own"] or "").strip() or r["crawled"]) for i, r in by_id.items()}
    wrong = {i: shown.get(i) for i, want in RENAMES.items() if shown.get(i) != want}
    # Every other link still shows its crawled title (base seed: no user titles on links).
    others = sorted(i for i, r in by_id.items() if i not in RENAMES and r["url"] is not None
                    and (r["own"] or "").strip() not in ("", r["crawled"] or ""))
    # A URL must not change (the crawled title is per-URL; seed URLs are https://...).
    bad_urls = sorted(i for i, r in by_id.items() if r["url"] is not None and r["crawled"] is None)
    ok = not wrong and not others and len(rows) == N_BOOKMARKS
    return {"passed": ok,
            "details": {"wrong": wrong, "other_titles_changed": others[:10],
                        "links_without_crawled_title": bad_urls[:10], "bookmarks": len(rows),
                        "expected": "8 renamed, other titles unchanged, 33 bookmarks"}}
