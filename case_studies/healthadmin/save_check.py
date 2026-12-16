"""What does the EMR authorization panel's Save button store? (original EMR, or a build)

Drives the EMR through its own UI with Playwright: open REF-2025-001 from the worklist, screenshot, click Save
(data-testid save-button), screenshot right after (the toast), compare the stored portal state (localStorage
portals_state) before and after the click, then reload and screenshot again. On the original EMR the Save shows
"Authorization saved successfully" and changes nothing in the stored state
(case_studies/healthadmin/data/note-loss-check.json, "original" -> "save").

    python case_studies/healthadmin/save_check.py http://<app>:3002 OUT.json   (Playwright + Chromium)
"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
REF = "REF-2025-001"


def state(page):
    return json.loads(page.evaluate("localStorage.getItem('portals_state')") or "{}")


def strip(s):        # drop timestamps that change on any write
    s = json.loads(json.dumps(s))
    s.pop("updatedAt", None)
    for v in s.values():
        if isinstance(v, dict):
            v.pop("updatedAt", None)
    return s


with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1600, "height": 1000})
    page.goto(f"{BASE}/emr/worklist")
    page.wait_for_load_state("networkidle")
    page.locator(f"[data-testid=\"patient-link-{REF}\"]").click()
    page.wait_for_url(f"**/emr/referral/{REF}**")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=OUT.replace(".json", "-1-before-save.png"))
    before = strip(state(page))
    page.locator('[data-testid="save-button"]').first.click()
    page.wait_for_timeout(400)
    toast = page.get_by_text("saved", exact=False).all_inner_texts()
    page.screenshot(path=OUT.replace(".json", "-2-after-save.png"))
    after = strip(state(page))
    page.reload()
    page.wait_for_load_state("networkidle")
    page.screenshot(path=OUT.replace(".json", "-3-after-reload.png"))
    emr = after.get("emr", {})
    res = {"toast_texts": toast, "state_changed_by_save": before != after,
           "communications_after": len(emr.get("communications") or []),
           "authReferenceNumber_after": (emr.get("currentReferral") or {}).get("authReferenceNumber")}

open(OUT, "w").write(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
