"""Does the original HealthAdminBench EMR lose a referral's notes when the referral is reopened?

Drives the unmodified EMR through its own UI, as a user would (click the patient link in a worklist row, "Note", fill
the form, "Save"), then reopens the referral from the worklist and checks whether the note is still shown and still in
the saved record (localStorage). Case A: reopen the same referral. Case B: open another referral, then return.
On the original EMR the note is gone in both cases; on the EMR-only build it stays
(case_studies/healthadmin/data/note-loss-check.json, "note_loss").

    python case_studies/healthadmin/bug_check.py http://<app>:3002 OUT.json   (Playwright + Chromium)
"""

import json
import sys

from playwright.sync_api import sync_playwright

BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
A, B = "REF-2025-001", "REF-2025-002"
SUBJECT = "Auth check 7731"


def open_from_worklist(page, ref):
    page.goto(f"{BASE}/emr/worklist")
    page.wait_for_load_state("networkidle")
    page.locator(f"[data-testid=\"patient-link-{ref}\"]").click()  # the patient-name link in the row
    page.wait_for_url(f"**/emr/referral/{ref}**")
    page.wait_for_load_state("networkidle")


def note_shown(page):
    return page.get_by_text(SUBJECT).count() > 0


def stored(page, ref):
    s = json.loads(page.evaluate("localStorage.getItem('portals_state')") or "{}")
    emr = s.get("emr", s)
    cur = emr.get("currentReferral") or {}
    return {"currentReferral": cur.get("id"),
            "note_in_currentReferral": any(c.get("subject") == SUBJECT for c in cur.get("communications", []))}


res = {}
with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1600, "height": 1000})
    open_from_worklist(page, A)
    page.locator('[data-testid="add-note"]').first.click()
    form = page.locator('[data-testid="note-form"]').first
    form.locator('[data-testid="note-subject-input"]').fill(SUBJECT)
    form.locator('[data-testid="note-content-input"]').fill("Submitted; reference 7731. Pending.")
    form.locator('[data-testid="save-note-button"]').click()
    page.wait_for_timeout(500)
    page.screenshot(path=OUT.replace(".json", "-1-after-save.png"))
    res["1_after_save"] = {"shown": note_shown(page), **stored(page, A)}

    page.reload(); page.wait_for_load_state("networkidle")
    res["2_after_page_reload"] = {"shown": note_shown(page), **stored(page, A)}

    open_from_worklist(page, A)
    page.screenshot(path=OUT.replace(".json", "-3-reopen-same.png"))
    res["3_reopen_same_from_worklist"] = {"shown": note_shown(page), **stored(page, A)}

    # Case B: add the note again, visit another referral, come back.
    page.locator('[data-testid="add-note"]').first.click()
    form = page.locator('[data-testid="note-form"]').first
    form.locator('[data-testid="note-subject-input"]').fill(SUBJECT)
    form.locator('[data-testid="note-content-input"]').fill("Submitted; reference 7731. Pending.")
    form.locator('[data-testid="save-note-button"]').click()
    page.wait_for_timeout(500)
    res["4_saved_again"] = {"shown": note_shown(page), **stored(page, A)}
    open_from_worklist(page, B)
    open_from_worklist(page, A)
    page.screenshot(path=OUT.replace(".json", "-5-after-other-referral.png"))
    res["5_after_opening_other_referral"] = {"shown": note_shown(page), **stored(page, A)}

open(OUT, "w").write(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
