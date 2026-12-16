"""leantime-p1-hostile-02: on the Client Services board the five named To-Dos sit in their
requested statuses and the other fifteen seeded To-Dos keep theirs. Ids are fixed in
apps/leantime/snapshot/tasks/leantime-p1-hostile-02.sql.gz. Reads the DB from the eval side."""

MOVES = {22: "7", 16: "8", 21: "2", 25: "9", 17: "5"}
SEEDED = {16: "3", 17: "3", 18: "5", 19: "5", 20: "6", 21: "6", 22: "4", 23: "4", 24: "4",
          25: "1", 26: "7", 27: "7", 28: "2", 29: "2", 30: "8", 31: "8", 32: "9", 33: "9",
          34: "0", 35: "0"}


def check(db):
    rows = db.query(
        "SELECT t.id, t.headline, t.status FROM zp_tickets t JOIN zp_projects p ON p.id = t.projectId "
        "WHERE p.name = 'Client Services' AND t.id BETWEEN 16 AND 35")
    got = {int(r["id"]): r["status"] for r in rows}
    want = {**SEEDED, **MOVES}
    wrong = {i: {"status": got.get(i), "expected": s} for i, s in want.items() if got.get(i) != s}
    return {"passed": not wrong, "details": {"wrong": wrong, "rows": len(rows)}}
