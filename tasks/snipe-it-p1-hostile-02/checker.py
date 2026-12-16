"""snipe-it-p1-hostile-02: iPhone HPL-0011 is checked out to Yuki Tanaka, still deployable
and not deleted; every other asset keeps its assignment. Reads the DB from the eval side only.
"""

USER = "App\\Models\\User"
WANT = {"HPL-0001": "ravi.patel", "HPL-0002": "aisha.khan", "HPL-0003": "maria.gonzalez",
        "HPL-0004": "yuki.tanaka", "HPL-0006": "liam.oconnor", "HPL-0008": "ravi.patel",
        "HPL-0011": "yuki.tanaka"}


def check(db):
    rows = db.query("SELECT a.asset_tag, u.username FROM assets a JOIN users u ON u.id = a.assigned_to "
                    "WHERE a.assigned_type = @p1 AND a.deleted_at IS NULL", USER)
    got = {r["asset_tag"]: r["username"] for r in rows}
    phone = db.query("SELECT a.deleted_at, s.deployable, a.assigned_type FROM assets a "
                     "JOIN status_labels s ON s.id = a.status_id WHERE a.asset_tag = 'HPL-0011'")
    problems = []
    if got != WANT:
        problems.append(f"assignments: {got}")
    if len(phone) != 1 or phone[0]["deleted_at"] or phone[0]["deployable"] != "1":
        problems.append(f"HPL-0011 state: {phone}")
    return {"passed": not problems, "details": {"HPL-0011": got.get("HPL-0011"), "problems": problems}}
