"""snipe-it-p1-afford-01: everything Ravi Patel held (6 assets, 6 license seats, 6
accessories) is now checked out to Daniel Okafor, Ravi holds nothing, and everyone else's
holdings, seat counts and accessory quantities are unchanged. Any route counts (one by one,
bulk, or a transfer feature). Reads the DB from the eval side only.
"""
from collections import Counter

FROM, TO = "ravi.patel", "daniel.okafor"
ITEMS = {
    "assets": ["HPL-0001", "HPL-0008", "HPL-0014", "HPL-0015", "HPL-0016", "HPL-0017"],
    "seats": ["Microsoft 365 Business Standard", "JetBrains All Products Pack", "Slack Pro",
              "1Password Business", "Zoom Workplace Pro", "Figma Professional"],
    "accessories": ["Logitech MX Keys", "Logitech MX Master 3S", "Jabra Evolve2 65 Headset",
                    "Anker 563 USB-C Dock", "Logitech Brio 4K Webcam", "Rain Design mStand"],
}
# Everyone else's holdings after the seed: (item, username) -> count.
OTHERS = {
    "assets": {("HPL-0002", "aisha.khan"): 1, ("HPL-0003", "maria.gonzalez"): 1,
               ("HPL-0004", "yuki.tanaka"): 1, ("HPL-0006", "liam.oconnor"): 1,
               ("HPL-0011", "maria.gonzalez"): 1},
    "seats": {("Microsoft 365 Business Standard", "aisha.khan"): 1,
              ("Microsoft 365 Business Standard", "maria.gonzalez"): 1,
              ("Microsoft 365 Business Standard", "liam.oconnor"): 1,
              ("Adobe Acrobat Pro", "liam.oconnor"): 1, ("JetBrains All Products Pack", "aisha.khan"): 1,
              ("Slack Pro", "yuki.tanaka"): 1, ("Zoom Workplace Pro", "liam.oconnor"): 1},
    "accessories": {("Logitech MX Keys", "liam.oconnor"): 1, ("Jabra Evolve2 65 Headset", "aisha.khan"): 1},
}
USER = "App\\Models\\User"


def holdings(db):
    assets = db.query("SELECT a.asset_tag AS item, u.username FROM assets a JOIN users u ON u.id = a.assigned_to "
                      "WHERE a.assigned_type = @p1 AND a.deleted_at IS NULL", USER)
    seats = db.query("SELECT l.name AS item, u.username FROM license_seats s JOIN licenses l ON l.id = s.license_id "
                     "JOIN users u ON u.id = s.assigned_to WHERE s.deleted_at IS NULL AND l.deleted_at IS NULL")
    accs = db.query("SELECT a.name AS item, u.username FROM accessories_checkout c "
                    "JOIN accessories a ON a.id = c.accessory_id JOIN users u ON u.id = c.assigned_to "
                    "WHERE c.assigned_type = @p1 AND a.deleted_at IS NULL", USER)
    return {k: Counter((r["item"], r["username"]) for r in rows)
            for k, rows in (("assets", assets), ("seats", seats), ("accessories", accs))}


def check(db):
    got = holdings(db)
    problems = []
    for kind, items in ITEMS.items():
        want = Counter(dict(OTHERS[kind]))
        for item in items:
            want[(item, TO)] += 1
        if got[kind] != want:
            extra = dict(got[kind] - want)
            missing = dict(want - got[kind])
            problems.append(f"{kind}: unexpected {extra}, missing {missing}")
    totals = db.query("SELECT (SELECT COALESCE(SUM(seats), 0) FROM licenses WHERE deleted_at IS NULL) AS seats, "
                      "(SELECT COUNT(*) FROM license_seats WHERE deleted_at IS NULL) AS seat_rows, "
                      "(SELECT COALESCE(SUM(qty), 0) FROM accessories WHERE deleted_at IS NULL) AS acc_qty")[0]
    if (totals["seats"], totals["seat_rows"], totals["acc_qty"]) != ("118", "118", "58"):
        problems.append(f"license or accessory totals changed: {totals}")
    users = db.query("SELECT COUNT(*) AS n FROM users WHERE username IN (@p1, @p2) AND deleted_at IS NULL", FROM, TO)
    if users[0]["n"] != "2":
        problems.append("a user account was deleted")
    return {"passed": not problems, "details": {"problems": problems[:6]}}
