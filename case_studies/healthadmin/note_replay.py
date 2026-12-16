"""Replay one original-EMR exam agent's note steps on any build, as a scripted before-and-after of the note-loss bug.

The agent (exam run emr-easy-3 on the original apps, exam-stock/emr-easy-3-040113 in the clips' exam pass, see
case_studies/healthadmin/clips.py; actions 6-17) opened Doe, John's referral REF-2025-001 from the worklist,
saved a note (subject and text below, copied from its trajectory), went back to the worklist and reopened the same
referral. On the original EMR the note was then gone. This script does the same steps through the EMR's own UI with
Playwright, at the agent's screen size (1280x800), and takes screenshots: 1 after saving, 2 the worklist, 3 the
reopened referral's Communications. The note category is left at the form's default (the category does not affect
whether the note survives).

    python case_studies/healthadmin/note_replay.py http://<app>:3002 OUT.json   (Playwright + Chromium)
"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
REF = "REF-2025-001"
SUBJECT = "Insurance coverage verification - Active"
CONTENT = ("Verified insurance coverage for Doe, John (60M), referral REF-2025-001, by reviewing Coverage & "
           "Authorization Requirements in the portal. Aetna PPO, member ID AET123456789, is listed as active, effective "
           "01/01/2026 through 12/31/2026, encompassing the 03/15/2026 date of service. This verification confirms "
           "coverage status only, not prior authorization approval.")


def shot(page, n, name):
    page.screenshot(path=OUT.replace(".json", f"-{n}-{name}.png"))


def show_comms(page):
    page.locator("h3", has_text="Communications").first.scroll_into_view_if_needed()
    page.mouse.wheel(0, 250)
    page.wait_for_timeout(300)


def open_from_worklist(page):
    page.locator(f"[data-testid=\"patient-link-{REF}\"]").click()
    page.wait_for_url(f"**/emr/referral/{REF}**")
    page.wait_for_load_state("networkidle")


res = {}
with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1280, "height": 800})
    page.goto(f"{BASE}/emr/worklist")
    page.wait_for_load_state("networkidle")
    open_from_worklist(page)
    page.locator('[data-testid="add-note"]').first.click()
    form = page.locator('[data-testid="note-form"]').first
    form.locator('[data-testid="note-subject-input"]').fill(SUBJECT)
    form.locator('[data-testid="note-content-input"]').fill(CONTENT)
    form.locator('[data-testid="save-note-button"]').click()
    page.wait_for_timeout(500)
    show_comms(page)
    shot(page, 1, "note-saved")
    res["after_save_shown"] = page.get_by_text(SUBJECT).count() > 0

    page.get_by_text("Back to Worklist").first.click()
    page.wait_for_url("**/emr/worklist**")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(4000)                      # let the "Note added" toast disappear
    shot(page, 2, "worklist")

    open_from_worklist(page)
    show_comms(page)
    shot(page, 3, "reopened")
    res["after_reopen_shown"] = page.get_by_text(SUBJECT).count() > 0

open(OUT, "w").write(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
