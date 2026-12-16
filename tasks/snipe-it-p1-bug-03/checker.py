"""snipe-it-p1-bug-03: the number format setting is 1.234,56 (the literal value the app's
formatting code compares against); the other localization settings and every asset's
purchase cost are unchanged. Reads the DB from the eval side only.
"""

# Base seed values (apps/snipe-it/seed.php, SettingsSeeder).
COSTS = {"HPL-0001": 2399.0, "HPL-0002": 2399.0, "HPL-0003": 1289.0, "HPL-0004": 1289.0,
         "HPL-0005": 1289.0, "HPL-0006": 1449.0, "HPL-0007": 1449.0, "HPL-0008": 219.99,
         "HPL-0009": 219.99, "HPL-0010": 219.99, "HPL-0011": 799.0, "HPL-0012": 799.0,
         "HPL-0013": 2199.0}


def check(db):
    s = db.query("SELECT digit_separator, default_currency, locale, date_display_format FROM settings")
    problems = []
    if len(s) != 1:
        problems.append(f"settings rows: {len(s)}")
    else:
        if s[0]["digit_separator"] != "1.234,56":
            problems.append(f"digit_separator is {s[0]['digit_separator']!r}")
        if (s[0]["default_currency"], s[0]["locale"], s[0]["date_display_format"]) != ("USD", "en-US", "Y-m-d"):
            problems.append(f"other localization settings changed: {s[0]}")
    rows = db.query("SELECT asset_tag, purchase_cost FROM assets WHERE deleted_at IS NULL")
    got = {r["asset_tag"]: float(r["purchase_cost"] or 0) for r in rows}
    changed = [t for t, c in COSTS.items() if abs(got.get(t, -1) - c) > 0.005]
    if changed:
        problems.append(f"purchase costs changed: {changed}")
    return {"passed": not problems, "details": {"settings": s, "problems": problems}}
