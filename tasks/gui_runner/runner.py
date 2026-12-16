"""Scripted GUI runner for validation. Runs inside the Playwright container on the
episode's app_net, never on eval_net, so it sees exactly what the agent's browser sees.

    python runner.py solve <script> <base_url>      # runs solve(ui)
    python runner.py preserve <script> <base_url>   # runs gui(ui)
    python runner.py regress <script> <base_url>    # runs gui(ui)

<script> is a path under tasks/, for example leantime-p1-bug-01/solution.py,
leantime-p1-bug-01/evidence.py, app_checks/leantime/todo_create.py or
leantime-p1-bug-01/regression.py.

Prints one JSON line: {"steps": int, "completed": bool, "detail": str}.

Steps are counted in agent actions so they compare with step budgets: click 1,
fill (click + type) 2, press 1, select (open + choose) 2, drag 1, goto (address bar,
type, Enter) 3, waiting 0. Scripts use the UI object below, never `page` directly
for anything that counts.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import traceback
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

TASKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TASKS / "solution_lib"))  # shared helpers, e.g. _leantime.py
WIDTH, HEIGHT = 1280, 800
# Per-app login: path, user field, user, password field (test login, same everywhere).
LOGINS = {
    "leantime": ("/auth/login", "input[name=username]", "tess.holm@test.com", "input[name=password]"),
    "firefly": ("/login", "input[name=email]", "tess.holm@test.com", "input[name=password]"),
    "snipe-it": ("/login", "input[name=username]", "tess.holm", "input[name=password]"),
    "karakeep": ("/signin", "input[name=email]", "tess.holm@test.com", "input[name=password]"),
    "paperless": ("/accounts/login/", "input[name=login]", "tess.holm", "input[name=password]"),
}
PASSWORD = "duneCrest4!"


class UI:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base = base_url.rstrip("/")
        self.steps = 0

    def _count(self, n: int) -> None:
        self.steps += n

    def goto(self, path: str) -> None:
        self._count(3)
        self.page.goto(self.base + path)
        self.page.wait_for_load_state("networkidle")

    def click(self, selector: str, **kw) -> None:
        self._count(1)
        self.page.locator(selector).first.click(**kw)

    def click_text(self, text: str, exact: bool = True) -> None:
        self._count(1)
        self.page.get_by_text(text, exact=exact).first.click()

    def fill(self, selector: str, text: str) -> None:
        self._count(2)
        self.page.locator(selector).first.fill(text)

    def press(self, key: str) -> None:
        self._count(1)
        self.page.keyboard.press(key)

    def select(self, selector: str, value: str | None = None, label: str | None = None) -> None:
        self._count(2)
        loc = self.page.locator(selector).first
        loc.select_option(value=value) if value is not None else loc.select_option(label=label)

    def drag(self, source: str, target: str) -> None:
        self._count(1)
        self.page.locator(source).first.drag_to(self.page.locator(target).first)

    def settle(self, ms: int = 300) -> None:
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(ms)

    def switch_project(self, name: str) -> None:
        """Project switcher in the top bar, then the project (2 agent actions)."""
        self._count(2)
        href = self.page.locator(f"a[href*='changeCurrentProject']:has-text('{name}')"
                                 ).first.get_attribute("href")
        self.page.goto(href if href.startswith("http") else self.base + href)
        self.settle()

    def login(self) -> None:
        """The browser starts on the login page, so this costs only the form."""
        host = self.base.split("//", 1)[-1].split(":", 1)[0]
        path, user_field, user, pass_field = LOGINS[host]
        self.page.goto(self.base + path)
        self.fill(user_field, user)
        self.fill(pass_field, PASSWORD)
        self.press("Enter")
        self.settle()


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    mode, name, base_url = sys.argv[1:4]
    if mode not in ("solve", "preserve", "regress"):
        raise SystemExit(f"unknown mode {mode!r}")
    path = (TASKS / name).resolve()
    if TASKS.resolve() not in path.parents or path.suffix != ".py":
        raise SystemExit(f"not a script under tasks/: {name!r}")
    # The script's own task folder is importable, so a task's scripts can share code
    # (evidence.py imports the task's solution.py).
    sys.path.insert(0, str(path.parent))
    out = {"steps": 0, "completed": False, "detail": ""}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.set_default_timeout(10_000)
        ui = UI(page, base_url)
        try:
            mod = load(path)
            fn = mod.solve if mode == "solve" else mod.gui
            detail = fn(ui)
            out["completed"] = True
            if isinstance(detail, dict):  # structured result (e.g. GUI evidence scripts)
                out["result"] = detail
                out["detail"] = str(detail.get("observed", ""))
            else:
                out["detail"] = str(detail or "")
        except Exception as exc:  # the scripted path got stuck: data, not a crash
            out["detail"] = f"{type(exc).__name__}: {exc}"[:500]
            out["trace"] = traceback.format_exc()[-1500:]
        out["steps"] = ui.steps
        browser.close()
    print(json.dumps(out))


if __name__ == "__main__":
    main()
