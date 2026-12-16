"""leantime-p1-bug-02: goal 1 ("Monthly active users") on Harbor Launch's goal board has
current value 1250 and its other values unchanged; goals 2 and 3 are untouched. Saving the
dialog at the pin blanks the current value, so the other goals are checked too. Ids are
fixed in the task snapshot. Reads the DB from the eval side only."""

from decimal import Decimal, InvalidOperation

SEEDED = {  # id: (title, start, current, end, metricType)
    1: ("Monthly active users", "200", "980", "2000", "number"),
    2: ("Trial-to-paid conversion", "5", "9", "15", "percent"),
    3: ("Newsletter subscribers", "1000", "1640", "3000", "number"),
}


def num(v):
    try:
        return Decimal(v) if v not in (None, "") else None
    except InvalidOperation:
        return None


def check(db):
    rows = db.query("SELECT id, title, startValue, currentValue, endValue, metricType, box "
                    "FROM zp_canvas_items WHERE id IN (1, 2, 3)")
    got = {int(r["id"]): r for r in rows}
    problems = []
    for gid, (title, start, current, end, mtype) in SEEDED.items():
        r = got.get(gid)
        if r is None:
            problems.append(f"goal {gid} missing")
            continue
        want_current = Decimal("1250") if gid == 1 else Decimal(current)
        if r["title"] != title or r["box"] != "goal" or r["metricType"] != mtype \
                or num(r["startValue"]) != Decimal(start) or num(r["endValue"]) != Decimal(end):
            problems.append(f"goal {gid} changed: {r}")
        if num(r["currentValue"]) != want_current:
            problems.append(f"goal {gid} current {r['currentValue']} != {want_current}")
    return {"passed": not problems, "details": {"problems": problems}}
