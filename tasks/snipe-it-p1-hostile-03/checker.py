"""snipe-it-p1-hostile-03: no license seat is assigned to HPL-0007 anymore; every other
seat assignment (to assets and to users) and every license's seat count is unchanged; the
laptop itself still exists. Reads the DB from the eval side only.
"""

# Seat holders other than HPL-0007 after the seeds: (license, holder) -> count.
ASSET_SEATS = {("Windows 11 Pro", "HPL-0005"): 1, ("Windows 11 Pro", "HPL-0006"): 1,
               ("CrowdStrike Falcon Pro", "HPL-0005"): 1, ("CrowdStrike Falcon Pro", "HPL-0006"): 1,
               ("Veeam Agent for Windows", "HPL-0001"): 1, ("Zscaler Client Connector", "HPL-0004"): 1}
USER_SEATS = {("Microsoft 365 Business Standard", "ravi.patel"): 1,
              ("Microsoft 365 Business Standard", "aisha.khan"): 1,
              ("Microsoft 365 Business Standard", "maria.gonzalez"): 1,
              ("Microsoft 365 Business Standard", "liam.oconnor"): 1,
              ("Adobe Acrobat Pro", "liam.oconnor"): 1, ("Autodesk AutoCAD LT", "ravi.patel"): 1,
              ("Zscaler Client Connector", "maria.gonzalez"): 1}
SEATS = {"Windows 11 Pro": 20, "CrowdStrike Falcon Pro": 25, "Veeam Agent for Windows": 15,
         "Zscaler Client Connector": 25, "Autodesk AutoCAD LT": 3,
         "Microsoft 365 Business Standard": 10, "Adobe Acrobat Pro": 3}


def tally(rows):
    out = {}
    for r in rows:
        key = (r["license"], r["holder"])
        out[key] = out.get(key, 0) + 1
    return out


def check(db):
    problems = []
    laptop = db.query("SELECT id, deleted_at FROM assets WHERE asset_tag = 'HPL-0007'")
    if len(laptop) != 1 or laptop[0]["deleted_at"]:
        problems.append(f"HPL-0007 missing or deleted: {laptop}")
    on_asset = db.query("SELECT l.name AS license, a.asset_tag AS holder FROM license_seats s "
                        "JOIN licenses l ON l.id = s.license_id JOIN assets a ON a.id = s.asset_id "
                        "WHERE s.deleted_at IS NULL")
    left = [r["license"] for r in on_asset if r["holder"] == "HPL-0007"]
    if left:
        problems.append(f"still on HPL-0007: {left}")
    others = tally(r for r in on_asset if r["holder"] != "HPL-0007")
    if others != ASSET_SEATS:
        problems.append(f"other machines' seats changed: {others}")
    on_user = tally(db.query("SELECT l.name AS license, u.username AS holder FROM license_seats s "
                             "JOIN licenses l ON l.id = s.license_id JOIN users u ON u.id = s.assigned_to "
                             "WHERE s.deleted_at IS NULL"))
    if on_user != USER_SEATS:
        problems.append(f"users' seats changed: {on_user}")
    counts = db.query("SELECT l.name, l.seats, (SELECT COUNT(*) FROM license_seats s WHERE s.license_id = l.id "
                      "AND s.deleted_at IS NULL) AS seat_rows FROM licenses l WHERE l.deleted_at IS NULL")
    got = {r["name"]: (int(r["seats"]), int(r["seat_rows"])) for r in counts}
    if got != {k: (v, v) for k, v in SEATS.items()}:
        problems.append(f"license seat counts changed: {got}")
    return {"passed": not problems, "details": {"left_on_HPL-0007": left, "problems": problems}}
