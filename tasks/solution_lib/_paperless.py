"""Shared scripted-GUI helpers for Paperless-ngx solutions (counted in agent actions).

Solutions log in with login() here (it waits for the dashboard). Document ids are
looked up through the API the page itself uses (not counted: a user would click the
document in the list, which `open_doc` counts as one action plus the list page).
"""

PASSWORD = "duneCrest4!"


def login(ui):
    """The browser starts on the login page, so this costs only the form."""
    ui.page.goto(ui.base + "/accounts/login/")
    ui.fill("input[name=login]", "tess.holm")
    ui.fill("input[name=password]", PASSWORD)
    ui.press("Enter")
    ui.page.wait_for_url("**/dashboard**", timeout=30_000)
    ui.settle(1000)


def doc_id(ui, title):
    r = ui.page.request.get(ui.base + "/api/documents/", params={"title__iexact": title})
    results = r.json()["results"]
    assert len(results) == 1, f"{title!r}: {len(results)} matches"
    return results[0]["id"]


def open_doc(ui, title):
    """Documents list -> click the document (counted as a 1-click open from the list)."""
    did = doc_id(ui, title)
    ui._count(1)
    ui.page.goto(f"{ui.base}/documents/{did}/details")
    ui.page.wait_for_selector("pngx-input-tags ng-select", timeout=30_000)
    ui.settle(800)
    return did


def add_tag(ui, name):
    ui.click("pngx-input-tags ng-select input")
    ui._count(2)
    ui.page.keyboard.type(name)
    ui.page.wait_for_timeout(600)
    ui.click(f"ng-dropdown-panel .ng-option:has-text('{name}')")
    ui.page.wait_for_timeout(400)


def save_doc(ui):
    ui.click("button:has-text('Save'):not(:has-text('&')):not(:has-text('next'))")
    ui.settle(1500)


# --- document list and bulk editor ------------------------------------------------

def documents(ui, query=""):
    ui.goto("/documents" + query)
    ui.page.wait_for_selector("pngx-document-card-small, pngx-document-card-large, table", timeout=30_000)
    ui.settle(800)


def search(ui, text):
    """Type into the list's text filter (Title & content by default) and wait for results."""
    ui.fill("pngx-filter-editor input[role=combobox], pngx-filter-editor input.form-control", text)
    ui.page.wait_for_timeout(1500)
    ui.settle(800)


def select_all(ui):
    """The list header's "Select: Page | All" button group: All (every matching document)."""
    ui.click("pngx-document-list button.btn-outline-primary:visible:text-is('All')")
    ui.page.wait_for_timeout(800)


def _dropdown(ui, title):
    return f"pngx-bulk-editor pngx-filterable-dropdown[title='{title}']"


def bulk_toggle(ui, title, names, apply=True):
    """Open a bulk-editor dropdown (Tags, Correspondent, ...), click each named item (filter
    first), then Apply and confirm."""
    dd = _dropdown(ui, title)
    ui.click(f"{dd} button.dropdown-toggle")
    ui.page.wait_for_timeout(400)
    for name in names:
        ui.fill(f"{dd} input[placeholder^='Filter']", name)
        ui.page.wait_for_timeout(300)
        ui.click(f"{dd} pngx-toggleable-dropdown-button button:has(:text-is('{name}'))")
        ui.page.wait_for_timeout(300)
    if apply:
        ui.click(f"{dd} button:has-text('Apply')")
        confirm(ui)


def confirm(ui):
    ui.page.wait_for_selector("ngb-modal-window", timeout=10_000)
    ui.click("ngb-modal-window .modal-footer button:not(.btn-outline-secondary)")
    ui.page.wait_for_selector("ngb-modal-window", state="detached", timeout=15_000)
    ui.settle(2000)


def api_post_form(ui, path, payload):
    """POST JSON through Django REST framework's browsable API page (a GUI the browser
    shows at the URL): open the page, paste into the Raw data content box, press POST."""
    import json
    ui.goto(path)
    ui.page.wait_for_selector("textarea[name=_content]", timeout=30_000)
    ui.fill("textarea[name=_content]", json.dumps(payload))
    ui.click("form:has(textarea[name=_content]) button:has-text('POST')")
    ui.settle(2500)
    return ui.page.locator(".response-info, pre").first.inner_text()[:300]


def set_date(ui, selector, iso):
    """Type a date into a pngx-input-date field in the format its placeholder shows."""
    inp = ui.page.locator(selector).first
    ph = (inp.get_attribute("placeholder") or "yyyy-mm-dd").lower()
    y, m, d = iso.split("-")
    text = ph.replace("yyyy", y).replace("mm", m).replace("dd", d)
    ui.fill(selector, text)
    ui.page.keyboard.press("Tab")
    ui.page.wait_for_timeout(300)


def add_custom_field(ui, name):
    """Detail page: Custom Fields dropdown -> filter -> pick the field -> Add."""
    dd = "pngx-custom-fields-dropdown"
    ui.click(f"{dd} button.dropdown-toggle")
    ui.fill(f"{dd} input[type=text]", name)
    ui.page.wait_for_timeout(300)
    ui.click(f"{dd} button:has-text('{name}'), {dd} .list-group-item:has-text('{name}')")
    add = ui.page.locator(f"{dd} button:has-text('Add')")
    if add.count() and add.first.is_visible():
        ui.click(f"{dd} button:has-text('Add')")
    ui.page.wait_for_timeout(500)


def link_document(ui, title):
    """Detail page: pick a document in the document-link field by typing its title."""
    sel = "pngx-input-document-link ng-select input"
    ui.click(sel)
    ui._count(2)
    ui.page.keyboard.type(title)
    ui.page.wait_for_timeout(1200)
    ui.click(f"ng-dropdown-panel .ng-option:has-text('{title}')")
    ui.page.wait_for_timeout(400)


def correspondent_id(ui, name):
    for c in ui.page.request.get(ui.base + "/api/correspondents/?page_size=1000").json()["results"]:
        if c["name"] == name:
            return c["id"]
    raise KeyError(name)


def set_select(ui, control, name):
    """Detail page: choose a value in a pngx-input-select (correspondent, document type)."""
    sel = f"pngx-input-select[formcontrolname={control}] ng-select input"
    ui.click(sel)
    ui._count(2)
    ui.page.keyboard.type(name)
    ui.page.wait_for_timeout(600)
    ui.click(f"ng-dropdown-panel .ng-option:has-text('{name}')")
    ui.page.wait_for_timeout(300)


def choose(ui, scope, control, title, option):
    """Pick an option in a pngx-input-select inside `scope` (e.g. a modal)."""
    sel = f"{scope} pngx-input-select[formcontrolname={control}][title='{title}'] ng-select"
    ui.click(f"{sel} .ng-select-container")
    ui.page.wait_for_timeout(400)
    ui.click(f"ng-dropdown-panel .ng-option:has-text('{option}')")
    ui.page.wait_for_timeout(500)

