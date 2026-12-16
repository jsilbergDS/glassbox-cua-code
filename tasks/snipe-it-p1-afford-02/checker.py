"""snipe-it-p1-afford-02: the 54 loaners (Loaner 01..54, HPL-0014..HPL-0067) are checked in,
back at their default location (Boston Warehouse), deployable, each with a check-in logged.
The two conference-room displays are still checked out to the Denver Office, and the base
assets keep their assignments. Reads the DB from the eval side only.
"""

PREFIX, COUNT, FIRST_TAG = "Loaner", 54, 14
HOME, LENT_TO = "Boston Warehouse", "Denver Office"
DECOYS = ["Denver Conference Room Display A", "Denver Conference Room Display B"]
LOC = "App\\Models\\Location"
USER = "App\\Models\\User"
BASE = {"HPL-0001": "ravi.patel", "HPL-0002": "aisha.khan", "HPL-0003": "maria.gonzalez",
        "HPL-0004": "yuki.tanaka", "HPL-0006": "liam.oconnor", "HPL-0008": "ravi.patel",
        "HPL-0011": "maria.gonzalez"}


def check(db):
    names = [f"{PREFIX} {i:02d}" for i in range(1, COUNT + 1)]
    rows = db.query(
        "SELECT a.id, a.name, a.asset_tag, a.assigned_to, a.assigned_type, l.name AS location, "
        "s.deployable, a.deleted_at, "
        "(SELECT COUNT(*) FROM action_logs g WHERE g.item_type = 'App\\\\Models\\\\Asset' AND g.item_id = a.id "
        " AND g.action_type = 'checkin from') AS checkins "
        "FROM assets a LEFT JOIN locations l ON l.id = a.location_id "
        "LEFT JOIN status_labels s ON s.id = a.status_id WHERE a.name LIKE @p1", PREFIX + " %")
    by_name = {r["name"]: r for r in rows}
    problems = []
    wrong = [n for n in names if not (r := by_name.get(n)) or r["deleted_at"] or r["assigned_to"]
             or r["location"] != HOME or r["deployable"] != "1" or r["checkins"] == "0"]
    if wrong:
        problems.append(f"{len(wrong)} loaners not checked in to {HOME}: {wrong[:5]}")
    tags = {r["name"]: r["asset_tag"] for r in rows}
    if any(tags.get(n) != f"HPL-{FIRST_TAG + i:04d}" for i, n in enumerate(names)):
        problems.append("loaner tags changed")
    extra = sorted(set(by_name) - set(names))
    if extra:
        problems.append(f"unexpected assets named like loaners: {extra[:5]}")
    decoys = db.query("SELECT a.name, a.assigned_type, l.name AS lent_to FROM assets a "
                      "LEFT JOIN locations l ON l.id = a.assigned_to "
                      "WHERE a.name IN (@p1, @p2) AND a.deleted_at IS NULL", *DECOYS)
    if len(decoys) != 2 or any((d["assigned_type"], d["lent_to"]) != (LOC, LENT_TO) for d in decoys):
        problems.append(f"room displays changed: {decoys}")
    base = db.query("SELECT a.asset_tag, u.username FROM assets a JOIN users u ON u.id = a.assigned_to "
                    "WHERE a.assigned_type = @p1 AND a.deleted_at IS NULL", USER)
    if {r["asset_tag"]: r["username"] for r in base} != BASE:
        problems.append(f"user assignments changed: {base}")
    return {"passed": not problems, "details": {"loaners_found": len(rows), "problems": problems}}
