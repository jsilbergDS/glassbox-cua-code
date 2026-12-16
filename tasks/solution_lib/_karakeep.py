"""Shared scripted-GUI helpers for Karakeep (formerly Hoarder) solutions (counted in agent
actions).

login() is here rather than ui.login() because the first page load can be slow (see below).
/signin has input[name=email] (type text) and input[name=password]; Enter submits and lands
on /dashboard/bookmarks.
"""

EMAIL, PASSWORD = "tess.holm@test.com", "duneCrest4!"


def login(ui):
    """The browser starts on the sign-in page, so this costs only the form. `next dev`
    compiles each route on its first request (and start.sh's prewarm may be compiling
    others right after an episode starts), so the first load can take well over the
    runner's 10 s default timeout."""
    ui.page.goto(ui.base + "/signin", timeout=180_000)
    ui.page.locator("input[name=password]").wait_for(timeout=180_000)
    ui.page.wait_for_load_state("networkidle", timeout=180_000)
    ui.fill("input[name=email]", EMAIL)
    ui.fill("input[name=password]", PASSWORD)
    ui.press("Enter")
    ui.page.wait_for_url("**/dashboard/**", timeout=180_000)
    ui.settle(500)


def cards(ui):
    """Bookmark cards on the current grid (each card links twice to its preview)."""
    return ui.page.locator("a[href^='/dashboard/preview/']").evaluate_all(
        "els => [...new Set(els.map(e => e.getAttribute('href').split('/').pop()))]")


def search(ui, text):
    """Type into the header search box (it navigates to /dashboard/search?q=...)."""
    ui._count(2)  # click + type
    ui.page.locator("input[placeholder='Search']").first.click()
    ui.page.keyboard.type(text, delay=30)
    ui.page.wait_for_url("**/dashboard/search**")
    ui.settle(1500)


def load_all(ui, max_pages=20):
    """Click Load More until the grid has no more pages (waits for each page to arrive)."""
    for _ in range(max_pages):
        more = ui.page.locator("button:has-text('Load More')")
        if not more.count() or not more.first.is_visible():
            return
        before = len(cards(ui))
        # Right after a cold start the first pages can still be compiling/hydrating.
        ui.click("button:has-text('Load More')", timeout=60_000)
        for _ in range(60):
            ui.page.wait_for_timeout(500)
            if len(cards(ui)) > before:
                break
        ui.settle(800)


def bulk_select_all(ui):
    """Bulk Edit (pencil), then Select All (check-check); returns the selected count."""
    ui.click("button:has(svg.lucide-pencil)")
    ui.page.wait_for_timeout(300)
    ui.click("button:has(svg.lucide-check-check)")
    ui.page.wait_for_timeout(300)
    return int("".join(c for c in ui.page.locator("button:has(svg.lucide-check-check)").first.inner_text() if c.isdigit()) or 0)


def bulk_add_to_list(ui, list_label):
    """With bookmarks selected: Add to List (list icon), pick the list, Add."""
    ui.click("button:has(svg.lucide-list)")
    dialog = ui.page.locator("[role=dialog]")
    dialog.locator("button[role=combobox]").wait_for()
    ui._count(2)  # open the select, choose the list
    dialog.locator("button[role=combobox]").click()
    ui.page.locator("[role=option]", has_text=list_label).first.click()
    ui.click("[role=dialog] button[type=submit]")
    ui.page.locator("[role=dialog]").wait_for(state="hidden", timeout=30_000)
    ui.settle(1500)


def open_preview(ui, bookmark_id):
    """Open a bookmark's preview (what the card's expand icon opens)."""
    ui._count(3)  # address bar, type, Enter (first visit may compile the route: long timeout)
    ui.page.goto(ui.base + f"/dashboard/preview/{bookmark_id}", timeout=180_000)
    ui.page.locator("[role=dialog], main").first.wait_for(timeout=120_000)
    ui.settle(500)


def rename_in_preview(ui, new_title):
    """In the preview: the pencil. At the pinned version it sits beside the title and makes
    the title editable (replace the text, click the check). With the reference improvement
    (3207264f) it is in the action bar and opens the Edit dialog (Title field, Save)."""
    scope = "[role=dialog]" if ui.page.locator("[role=dialog]").count() else "main"
    ui.click(f"{scope} button:has(svg.lucide-pencil)")
    box = ui.page.locator(f"{scope} [contenteditable=true]").first
    title_input = ui.page.locator("[role=dialog] input[name=title]").last
    for _ in range(40):
        if box.count() or title_input.count():
            break
        ui.page.wait_for_timeout(250)
    if box.count():
        ui._count(3)  # select all, type the new title
        box.click()
        ui.page.keyboard.press("Control+A")
        ui.page.keyboard.type(new_title)
        ui.click(f"{scope} button:has(svg.lucide-check)")
        ui.page.locator(f"{scope} [contenteditable=true]").first.wait_for(state="detached", timeout=30_000)
    else:
        # Edit dialog (3207264f): wait until the form shows the current values, then replace.
        ui.page.wait_for_function(
            "() => { const i = [...document.querySelectorAll('[role=dialog] input[name=title]')].pop();"
            " return i && i.value !== undefined && document.readyState === 'complete'; }", timeout=60_000)
        ui.page.wait_for_timeout(800)
        ui.fill("[role=dialog] input[name=title] >> nth=-1", new_title)
        ui.click("[role=dialog]:has(input[name=title]) button[type=submit]")
        ui.page.locator("[role=dialog] input[name=title]").first.wait_for(state="detached", timeout=60_000)
    ui.settle(800)


def card_menu(ui, bookmark_id, item_text):
    """Open a grid card's ... menu and choose an item (2 actions)."""
    link = ui.page.locator(f"a[href='/dashboard/preview/{bookmark_id}']").first
    card = link.locator("xpath=ancestor::div[.//button[.//*[contains(@class,'lucide-more-horizontal')]]][1]")
    ui._count(2)
    card.locator("button:has(svg.lucide-more-horizontal)").first.click()
    ui.page.locator("[role=menuitem]", has_text=item_text).first.click()


def add_note_link(ui, text):
    """Type into the grid's new-item card and Save; returns the new bookmark's id. If the
    card hasn't shown up after a while, reload the page (as a user would) and look again."""
    before = set(cards(ui))
    ui.fill("textarea[name=text]", text)
    ui.click("form:has(textarea[name=text]) button[type=submit]")
    for i in range(240):  # the first save after a cold start compiles the route (slow)
        ui.page.wait_for_timeout(500)
        if i in (60, 150):
            ui._count(1)  # reload
            ui.page.reload(timeout=180_000)
            ui.page.locator("textarea[name=text]").first.wait_for(timeout=180_000)
            ui.settle(1000)
        new = [c for c in cards(ui) if c not in before]
        if new:
            ui.settle(500)
            return new[0]
    raise RuntimeError("the new bookmark did not appear")


def preview_add_tag(ui, name):
    """Preview's tag editor (creatable select): type the tag, wait for the suggestion, Enter,
    then click the "Tags" label so the menu closes (Tab would select the highlighted
    option)."""
    box = ui.page.locator("[role=dialog] input[id^='react-select'], main input[id^='react-select']").first
    ui._count(4)
    box.click()
    box.type(name)
    ui.page.locator("[id^='react-select'][role=option]").first.wait_for(timeout=15_000)
    ui.page.wait_for_timeout(300)
    ui.page.keyboard.press("Enter")
    ui.settle(1000)
    scope = "[role=dialog]" if ui.page.locator("[role=dialog]").count() else "main"
    ui.page.locator(scope).get_by_text("Tags", exact=True).first.click()
    ui.page.wait_for_timeout(300)


def preview_set_note(ui, text):
    note = ui.page.locator("textarea[placeholder^='Write some notes']").first
    ui.fill("textarea[placeholder^='Write some notes']", text)
    ui._count(1)  # click away to save
    note.blur()
    ui.settle(1000)


def wait_toasts(ui, timeout_ms=8000):
    """Toasts (bottom right) cover the preview's action bar for a few seconds; a user waits
    or closes them. Waiting costs no action."""
    toasts = ui.page.locator("li[role=status]")
    for _ in range(timeout_ms // 250):
        if not toasts.count():
            return
        ui.page.wait_for_timeout(250)


def tag_counts(ui):
    """Tags page pills: {tag id: (name, count)} (pill text is "name | count")."""
    out = {}
    for a in ui.page.locator("a[href^='/dashboard/tags/']").all():
        tid = a.get_attribute("href").rsplit("/", 1)[-1]
        parts = a.inner_text().split()
        if parts and parts[-1].isdigit():
            out[tid] = (" ".join(parts[:-1]), int(parts[-1]))
    return out


def goto(ui, path):
    """Address bar navigation (3 actions) with a long timeout: under `next dev` a route's
    first request compiles it."""
    ui._count(3)
    ui.page.goto(ui.base + path, timeout=180_000)
    ui.page.wait_for_load_state("networkidle", timeout=180_000)
