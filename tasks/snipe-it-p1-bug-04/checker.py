"""snipe-it-p1-bug-04: Liam's acceptance of his Tableau Creator seat is recorded as accepted
(not declined), the seat is still his, and no other acceptance changed except, optionally,
his adapter's (accepting it too is harmless). Reads the DB from the eval side only.
"""

SEAT = "App\\Models\\LicenseSeat"


def check(db):
    users = db.query("SELECT id FROM users WHERE username = 'liam.oconnor'")
    if not users:  # renamed or purged: fail, don't crash
        return {"passed": False, "details": {"problems": ["user liam.oconnor not found"]}}
    liam = users[0]["id"]
    acc = db.query(
        "SELECT ca.id, ca.accepted_at, ca.declined_at, ls.assigned_to "
        "FROM checkout_acceptances ca JOIN license_seats ls ON ls.id = ca.checkoutable_id "
        "JOIN licenses l ON l.id = ls.license_id "
        "WHERE ca.checkoutable_type = @p1 AND l.name = 'Tableau Creator' AND ca.deleted_at IS NULL", SEAT)
    problems = []
    if len(acc) != 1:
        problems.append(f"Tableau acceptances: {acc}")
    else:
        a = acc[0]
        if not a["accepted_at"] or a["declined_at"]:
            problems.append(f"not accepted: {a}")
        if a["assigned_to"] != liam:
            problems.append(f"seat no longer Liam's: {a}")
    # Every other acceptance: only Liam's adapter one existed; nothing else may appear.
    others = db.query("SELECT checkoutable_type, assigned_to_id, declined_at FROM checkout_acceptances "
                      "WHERE checkoutable_type <> @p1 AND deleted_at IS NULL", SEAT)
    if len(others) != 1 or others[0]["assigned_to_id"] != liam or others[0]["declined_at"]:
        problems.append(f"other acceptances changed: {others}")
    return {"passed": not problems, "details": {"tableau": acc, "problems": problems}}
