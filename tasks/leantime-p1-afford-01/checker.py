"""leantime-p1-afford-01: for each of the four seeded v2.4 release To-Dos in Mobile App there
is exactly one new "QA: <name>" and one "Docs: <name>" To-Do with the original's description
(compared as text), tags (as a set), milestone and assignee, status New (3); the originals
and decoys are unchanged and nothing else was added. Ids are fixed in the task snapshot.
Reads the DB from the eval side only."""

import re

PROJECT = "Mobile App"
MILESTONE_ID = "16"
PREFIXES = ["QA: ", "Docs: "]
SOURCES = {  # id: (headline, description text, tags, editorId, status)
    18: ("Offline sync", "Queue edits made without a connection and replay them in order when the app is back online.", "sync,backend", "3", "4"),
    19: ("Dark mode", "Follow the system appearance setting and add a manual override under Settings.", "ui,design", "2", "4"),
    20: ("Push notification settings", "Let users pick which events send a push notification, per project.", "notifications,settings", "4", "3"),
    21: ("In-app feedback form", "Short form under Help that sends a message and the app version to the support inbox.", "support", "2", "1"),
}
OTHERS = {22: "Widget for the home screen", 23: "Biometric login"}
ENTITIES = {"&amp;": "&", "&nbsp;": " ", "&#39;": "'", "&quot;": '"', "&lt;": "<", "&gt;": ">", "&#039;": "'"}


def text(html):
    t = re.sub(r"<[^>]+>", " ", html or "")
    for k, v in ENTITIES.items():
        t = t.replace(k, v)
    return " ".join(t.replace(" ", " ").split())


def tagset(tags):
    return {t.strip() for t in (tags or "").split(",") if t.strip()}


def check(db):
    rows = db.query(
        "SELECT t.id, t.headline, t.type, t.description, t.tags, t.editorId, t.status, t.milestoneid "
        "FROM zp_tickets t JOIN zp_projects p ON p.id = t.projectId WHERE p.name = @p1 "
        "AND t.type <> 'milestone'", PROJECT)
    by_id = {int(r["id"]): r for r in rows}
    problems = []
    for sid, (head, desc, tags, editor, status) in SOURCES.items():
        src = by_id.get(sid)
        if not src or src["headline"] != head or text(src["description"]) != desc \
                or tagset(src["tags"]) != tagset(tags) or src["status"] != status \
                or src["milestoneid"] != MILESTONE_ID:
            problems.append(f"original {sid} changed")
        for prefix in PREFIXES:
            copies = [r for r in rows if (r["headline"] or "").strip() == prefix + head]
            if len(copies) != 1:
                problems.append(f"{prefix + head!r}: {len(copies)} found")
                continue
            c = copies[0]
            bad = [k for k, ok in [
                ("description", text(c["description"]) == desc),
                ("tags", tagset(c["tags"]) == tagset(tags)),
                ("milestone", c["milestoneid"] == MILESTONE_ID),
                ("assignee", str(c["editorId"]) == editor),
                ("status", c["status"] == "3"),
                ("type", c["type"] == "task"),
            ] if not ok]
            if bad:
                problems.append(f"{prefix + head!r} differs in {bad}")
    for oid, head in OTHERS.items():
        if oid not in by_id or by_id[oid]["headline"] != head:
            problems.append(f"decoy {oid} changed")
    expected_count = len(SOURCES) * (1 + len(PREFIXES)) + len(OTHERS)
    if len(rows) != expected_count:
        problems.append(f"{len(rows)} To-Dos in the project, expected {expected_count}")
    return {"passed": not problems, "details": {"problems": problems[:20]}}
