"""Read HealthAdminBench's app state from the agent's browser (eval side).

HealthAdminBench keeps all state in the browser's localStorage (key `portals_state`). The agent's
Chromium exposes its DevTools port on 127.0.0.1:9222 inside the browser container only
(apps/healthadmin/workspace.browser.yml). This script runs in the Playwright solver image with
`--network container:<browser container>`, so it shares that loopback; nothing on app_net and
nothing in the agent's shell can reach the port.

    docker run --rm --network container:gb-healthadmin-<ep>-browser-1 -v <repo>/case_studies/healthadmin:/gb/case_studies/healthadmin:ro \
        glassbox/solver:dev python3 /gb/case_studies/healthadmin/state.py read
    ... state.py mark-and-read | reload-and-read    # restart-test helpers

Prints one JSON line: {"portals_state": <object or null>, "url": <page url>}.
It only reads localStorage (and, for `act-and-read`, clicks once in the agent's own page).
"""

from __future__ import annotations

import json
import sys

from playwright.sync_api import sync_playwright

ORIGIN = "http://healthadmin:3002"


def portal_page(browser):
    for ctx in browser.contexts:
        for page in ctx.pages:
            if page.url.startswith(ORIGIN):
                return page
    urls = [pg.url for ctx in browser.contexts for pg in ctx.pages]
    raise RuntimeError(f"no page on the portal origin in the agent's browser: {urls}")


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "read"
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        page = portal_page(browser)
        if mode == "mark-and-read":
            # Test helper (restart test only): set the flag the app sets when the Diagnoses tab is
            # clicked, in the app's own saved state, so a later read shows whether it survived.
            page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('portals_state'));
                s.emr.agentActions.clickedDiagnosesTab = true; s.emr.gbRestartMarker = 'kept';
                localStorage.setItem('portals_state', JSON.stringify(s)); }""")
        elif mode == "reload-and-read":
            page.reload(wait_until="networkidle")
        state = page.evaluate("() => JSON.parse(localStorage.getItem('portals_state') || 'null')")
        print(json.dumps({"portals_state": state, "url": page.url}))


if __name__ == "__main__":
    main()
