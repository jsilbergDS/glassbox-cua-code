"""leantime-p1-afford-02 variant: every seeded open To-Do in Card Issuing's Statements milestone has
the tag "statements-q1" added (its other tags kept) and its due date moved exactly 3 days
later (calendar date); the done Statements To-Dos and the other milestone's To-Dos keep their
tags, due dates and statuses; no To-Do was deleted. The seeded values follow the seed's
formula (apps/leantime/seeds/_p1_bulk.php; ids fixed in the task snapshot). Reads the DB
from the eval side only."""

import datetime as dt

PROJECT = "Card Issuing"
TAG = "statements-q1"
SHIFT_DAYS = 3
OPEN, DONE, DECOYS = 12, 3, 5
FIRST_ID = 18
TAGSETS = ["backend", "api,backend", "", "frontend", "backend,urgent", "docs"]
STATUSES = [3, 4, 3, 1, 4, 2]


def seeded():
    out = {}
    for i in range(OPEN + DONE + DECOYS):
        due = dt.date(2026, 11, 9) + dt.timedelta(days=(i * 3) % 37)
        is_open = i < OPEN
        status = STATUSES[i % len(STATUSES)] if (is_open or i >= OPEN + DONE) else 0
        out[FIRST_ID + i] = {"open_in_milestone": is_open, "tags": TAGSETS[i % len(TAGSETS)],
                             "due": due, "status": str(status)}
    return out


def tagset(tags):
    return {t.strip() for t in (tags or "").split(",") if t.strip()}


def check(db):
    rows = db.query(
        "SELECT t.id, t.tags, t.dateToFinish, t.status FROM zp_tickets t "
        "JOIN zp_projects p ON p.id = t.projectId WHERE p.name = @p1 AND t.type <> 'milestone'",
        PROJECT)
    got = {int(r["id"]): r for r in rows}
    problems = []
    for tid, s in seeded().items():
        r = got.get(tid)
        if r is None:
            problems.append(f"{tid} missing")
            continue
        due = (r["dateToFinish"] or "")[:10]
        if s["open_in_milestone"]:
            want_tags = tagset(s["tags"]) | {TAG}
            want_due = (s["due"] + dt.timedelta(days=SHIFT_DAYS)).isoformat()
        else:
            want_tags = tagset(s["tags"])
            want_due = s["due"].isoformat()
        if tagset(r["tags"]) != want_tags:
            problems.append(f"{tid} tags {r['tags']!r}")
        if due != want_due:
            problems.append(f"{tid} due {due} != {want_due}")
        if r["status"] != s["status"]:
            problems.append(f"{tid} status {r['status']} != {s['status']}")
    extra = sorted(set(got) - set(seeded()))
    if extra:
        problems.append(f"new To-Dos {extra}")
    return {"passed": not problems, "details": {"problems": problems[:20], "count": len(problems)}}
