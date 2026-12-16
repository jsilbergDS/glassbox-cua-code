"""leantime-p1-bug-01: the Harbor Launch Ideas column "In Review" (key 'validation') is now
"Pilot"; the other five column labels keep their seeded names; the stored label set has
no other keys (at the pin the rename is stored under key 0, which breaks the board); the
seeded ideas still sit in their columns. Reads the DB from the eval side only."""

import re

SEEDED_LABELS = {"idea": "New Idea", "research": "Customer Discovery", "prototype": "Delivering",
                 "validation": "In Review", "implemented": "Accepted", "deferred": "Parked"}
SEEDED_IDEAS = {
    "Loyalty points for repeat buyers": "idea", "Gift wrapping at checkout": "idea",
    "Interview ten harbor shop owners": "research", "Live chat on the pricing page": "prototype",
    "Bundle discount for the starter kit": "validation", "Referral codes for partners": "validation",
    "Annual billing option": "implemented", "Printed catalog for trade fairs": "deferred",
}


def php_array(text):
    """Parse a PHP-serialized flat array of scalars (a:N:{k;v;...}) into a dict."""
    data = text.encode("utf-8")
    pos = 0

    def value():
        nonlocal pos
        kind = chr(data[pos])
        if kind == "s":
            m = re.compile(rb's:(\d+):"').match(data, pos)
            n = int(m.group(1))
            start = m.end()
            pos = start + n + 2  # closing quote and semicolon
            return data[start:start + n].decode("utf-8")
        if kind in "id":
            m = re.compile(rb"[id]:(-?[0-9.]+);").match(data, pos)
            pos = m.end()
            return int(m.group(1)) if kind == "i" else float(m.group(1))
        if kind == "b":
            m = re.compile(rb"b:([01]);").match(data, pos)
            pos = m.end()
            return m.group(1) == b"1"
        if kind == "N":
            pos += 2
            return None
        raise ValueError(f"unsupported serialized value at {pos}: {data[pos:pos + 20]!r}")

    m = re.compile(rb"a:(\d+):\{").match(data, pos)
    if not m:
        raise ValueError("not a serialized array")
    pos = m.end()
    out = {}
    for _ in range(int(m.group(1))):
        k = value()
        out[k] = value()
    return out


def check(db):
    proj = db.query("SELECT id FROM zp_projects WHERE name = 'Harbor Launch'")
    if len(proj) != 1:
        return {"passed": False, "details": {"error": "Harbor Launch project missing", "rows": proj}}
    pid = proj[0]["id"]
    rows = db.query("SELECT value FROM zp_settings WHERE `key` = @p1", f"projectsettings.{pid}.idealabels")
    labels, err = None, None
    if len(rows) == 1 and rows[0]["value"] is not None:
        try:
            labels = php_array(rows[0]["value"])
        except (ValueError, AttributeError, IndexError) as e:  # IndexError: truncated value
            err = str(e)
    expected = dict(SEEDED_LABELS, validation="Pilot")
    labels_ok = labels is not None and labels == expected
    items = db.query(
        "SELECT i.description, i.box FROM zp_canvas_items i JOIN zp_canvas c ON c.id = i.canvasId "
        "WHERE c.projectId = @p1 AND c.type = 'idea' AND c.title = 'Harbor product ideas'", pid)
    ideas = {r["description"]: r["box"] for r in items}
    ideas_ok = ideas == SEEDED_IDEAS
    return {"passed": labels_ok and ideas_ok,
            "details": {"labels": labels, "parse_error": err, "expected_labels": expected,
                        "ideas_unchanged": ideas_ok}}
