"""Development aid: list the controls on app pages, as the agent's browser sees them.

    python probe.py <base_url> <path> [<path> ...] [--click "<selector>"]

Logs in with the app's test user, opens each path and prints visible inputs, selects,
buttons and links with their on-screen boxes. --click opens something (e.g. a modal)
before listing. Not used by validation.
"""

import json
import sys

from playwright.sync_api import sync_playwright

JS = """() => [...document.querySelectorAll('input,select,textarea,button,a,[role=button],[onclick]')]
  .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; })
  .map(e => { const r = e.getBoundingClientRect();
    return {tag: e.tagName.toLowerCase(), name: e.name || null, id: e.id || null,
            type: e.type || null, cls: (e.className && e.className.baseVal === undefined ? e.className : '').slice(0, 60),
            text: (e.innerText || e.value || e.title || e.getAttribute('aria-label') || '').trim().slice(0, 50),
            href: e.getAttribute('href'), box: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)],
            onscreen: r.x >= 0 && r.y >= 0 && r.right <= innerWidth && r.bottom <= innerHeight}; })"""


def main():
    args = sys.argv[1:]
    base = args.pop(0).rstrip("/")
    clicks = []
    while "--click" in args:
        i = args.index("--click")
        clicks.append(args[i + 1])
        del args[i:i + 2]
    with sync_playwright() as p:
        page = p.chromium.launch().new_page(viewport={"width": 1280, "height": 800})
        from runner import LOGINS, PASSWORD
        host = base.split("//", 1)[-1].split(":", 1)[0]
        lpath, ufield, user, pfield = LOGINS[host]
        page.goto(base + lpath)
        page.fill(ufield, user)
        page.fill(pfield, PASSWORD)
        page.keyboard.press("Enter")
        page.wait_for_load_state("networkidle")
        for path in args:
            page.goto(base + path)
            page.wait_for_load_state("networkidle")
            for sel in clicks:
                page.locator(sel).first.click()
                page.wait_for_timeout(1500)
            print(json.dumps({"url": page.url, "title": page.title(),
                              "controls": page.evaluate(JS)}, indent=None))


if __name__ == "__main__":
    main()
