"""snipe-it-p1-afford-03 variant: a fieldset named "Network Switch Profile - Branch" exists with exactly
the source fieldset's fields (the same custom fields, not look-alikes), in the same order,
with the same required flags. The source and the other fieldsets are unchanged, no custom
field was added or removed, and the switch model still uses the source fieldset.
Reads the DB from the eval side only.
"""

SOURCE, COPY = "Network Switch Profile", "Network Switch Profile - Branch"
MODEL = "Catalyst 9300-48P"
N_FIELDS, N_REQUIRED, ALL_FIELDS = 30, 9, 33  # source fields, required ones, custom fields in all (incl. the stock MAC Address)


def members(db, fieldset_id):
    rows = db.query("SELECT f.id, f.name, p.required, p.`order` AS ord FROM custom_field_custom_fieldset p "
                    "JOIN custom_fields f ON f.id = p.custom_field_id WHERE p.custom_fieldset_id = @p1 "
                    "ORDER BY p.`order`, p.id", fieldset_id)
    return [(r["id"], r["name"], r["required"]) for r in rows]


def check(db):
    problems = []
    sets = db.query("SELECT id, name FROM custom_fieldsets")
    by_name = {}
    for s in sets:
        by_name.setdefault(s["name"].strip(), []).append(s["id"])
    src, cpy = by_name.get(SOURCE, []), by_name.get(COPY, [])
    if len(src) != 1 or len(cpy) != 1:
        return {"passed": False, "details": {"fieldsets": sets, "problems": ["source or copy missing/duplicated"]}}
    src_fields, copy_fields = members(db, src[0]), members(db, cpy[0])
    if len(src_fields) != N_FIELDS or sum(r == "1" for _, _, r in src_fields) != N_REQUIRED:
        problems.append(f"source changed: {len(src_fields)} fields")
    if copy_fields != src_fields:
        mism = [i for i, (a, b) in enumerate(zip(src_fields, copy_fields)) if a != b]
        problems.append(f"copy differs: {len(copy_fields)} fields vs {len(src_fields)}; "
                        f"first mismatches at positions {mism[:5]}")
    extra = sorted(set(by_name) - {SOURCE, COPY, "Laptop Details", "Asset with MAC Address"})
    if extra:
        problems.append(f"other fieldsets: {extra}")
    small = by_name.get("Laptop Details", [])
    if len(small) != 1 or len(members(db, small[0])) != 2:
        problems.append("Laptop Details changed")
    n = db.query("SELECT COUNT(*) AS n FROM custom_fields")[0]["n"]
    if n != str(ALL_FIELDS):
        problems.append(f"custom fields: {n}, expected {ALL_FIELDS}")
    m = db.query("SELECT fieldset_id FROM models WHERE name = @p1 AND deleted_at IS NULL", MODEL)
    if [r["fieldset_id"] for r in m] != [src[0]]:
        problems.append(f"{MODEL} no longer uses {SOURCE}: {m}")
    return {"passed": not problems, "details": {"copy_fields": len(copy_fields), "problems": problems}}
