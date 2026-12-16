"""Shared scripted-GUI helpers for Mealie solutions (counted in agent actions).

Works on both frontends used by the task versions: Nuxt 2 / Vuetify 2 (v1.x and the
default pin) and Nuxt 3 / Vuetify 3 (v3.x).
"""

EMAIL, PASSWORD = "tess.holm@test.com", "duneCrest4!"


def login(ui):
    """The browser starts on /login, so this costs only the form (as ui.login())."""
    ui.page.goto(ui.base + "/login")
    ui.page.wait_for_selector("input[name=login], input[name=username]", timeout=30000)
    ui.fill("input[name=login], input[name=username]", EMAIL)
    ui.fill("input[name=password]", PASSWORD)
    ui.press("Enter")
    ui.page.wait_for_url(lambda u: "/login" not in u, timeout=30000)
    ui.settle(800)


def visit(ui, path, ready=None, ms=800):
    """Address-bar navigation (3 actions), then wait for the SPA to render."""
    ui.goto(path)
    if ready:
        ui.page.wait_for_selector(ready, timeout=30000)
    ui.page.wait_for_timeout(ms)


def toast_text(ui):
    loc = ui.page.locator(".v-snack__content, .v-snackbar__content")
    return " ".join(loc.all_inner_texts()).strip()


def merge_foods(ui, src, dst):
    """Foods page > Combine > source, target > Confirm (the dialog may stay on an error)."""
    ui.click("button:visible:has-text('Combine')")
    ui.page.get_by_text("Combining the selected", exact=False).first.wait_for(timeout=10000)
    pick_nth(ui, 0, src)
    pick_nth(ui, 1, dst)
    ui.click(".v-dialog--active button:has-text('Confirm'), .v-overlay--active button:has-text('Confirm')")
    ui.settle(1200)
    if ui.page.get_by_text("Combining the selected", exact=False).first.is_visible():
        ui.press("Escape")  # still open (the merge failed): close it
        ui.page.wait_for_timeout(400)


def pick_nth(ui, n, text):
    """Type into the n-th text field of the open dialog (an autocomplete) and choose the option
    whose text is exactly `text`."""
    sel = ".v-dialog--active input[type=text], .v-overlay--active .v-card input[type=text]"
    ui._count(1)
    ui.page.locator(sel).nth(n).click()
    ui.page.keyboard.press("Control+A")
    ui.page.keyboard.type(text)
    ui._count(1)
    ui.page.wait_for_timeout(500)
    opt = ui.page.locator(".v-menu__content--active .v-list-item, .v-overlay--active .v-list-item").filter(has_text=text)
    exact = [i for i in range(opt.count()) if opt.nth(i).inner_text().strip().lower() == text.lower()]
    ui._count(1)
    opt.nth(exact[0] if exact else 0).click()
    ui.page.wait_for_timeout(300)


def delete_row(ui, row_text, confirm="Confirm"):
    """Data-table row containing `row_text` > its delete (trash) button > confirm dialog."""
    row = f"tr:has(td:text-is('{row_text}'))"
    ui.click(f"{row} button.text-error, {row} button:has(.mdi-delete), {row} button[class*=error]")
    ui.page.wait_for_timeout(500)
    ui.click(f".v-dialog--active button:has-text('{confirm}'), .v-overlay--active button:has-text('{confirm}')")
    ui.settle(1200)


def delete_all_rows(ui, path, limit=1000):
    """Delete every row of a Data Management table one at a time: each row's delete button
    (the last button in its actions cell), then Confirm. On v1.1.1 a deleted row stays in the
    table until the page is reloaded, so the page's rows are deleted in turn and the page is
    then reloaded (address bar). Returns how many were deleted."""
    n = 0
    while n < limit:
        visit(ui, path, ready="table tbody tr", ms=600)
        count = ui.page.locator("table tbody tr:has(button)").count()
        if count == 0:
            break
        for i in range(count):
            if n >= limit:
                break
            ui.page.wait_for_selector(".v-dialog--active", state="detached", timeout=10000)
            ui.click(f"table tbody tr:has(button) >> nth={i} >> button >> nth=-1")
            ui.page.locator(".v-dialog--active button:has-text('Confirm'), "
                            ".v-overlay--active button:has-text('Confirm')").first.wait_for(state="visible")
            with ui.page.expect_response(lambda r: r.request.method == "DELETE", timeout=10000):
                ui.click(".v-dialog--active button:has-text('Confirm'), "
                         ".v-overlay--active button:has-text('Confirm')")
            n += 1
    return n


def show_all_rows(ui):
    """Data-table footer: Rows per page > All (2 actions)."""
    ui.click(".v-data-footer__select .v-select__slot, .v-data-table-footer__items-per-page .v-field")
    ui.page.wait_for_timeout(300)
    ui.click(".menuable__content__active .v-list-item:has-text('All'), "
             ".v-overlay--active .v-list-item:has-text('All')")
    ui.page.wait_for_timeout(500)


def bulk_delete_all(ui, path):
    """With bulk actions on a Data Management table: Rows per page > All, header select-all,
    the bulk-actions menu > Delete, Confirm. (Without "All", select-all takes only the page,
    and the table keeps showing deleted rows until a reload.) Returns rows deleted."""
    visit(ui, path, ready="table tbody tr:has(button)", ms=1000)
    show_all_rows(ui)
    ui.click("table thead .v-simple-checkbox, table thead input[type=checkbox]")
    ui.page.wait_for_timeout(300)
    selected = ui.page.locator("table tbody tr.v-data-table__selected").count()
    ui.click(".v-card__actions button:has-text('Actions'), .v-card-actions button:has-text('Actions')")
    ui.page.wait_for_timeout(400)
    ui.click(".menuable__content__active .v-list-item:has-text('Delete'), "
             ".v-overlay--active .v-list-item:has-text('Delete')")
    ui.page.wait_for_timeout(400)
    done = []
    ui.page.on("response", lambda r: done.append(1) if r.request.method == "DELETE" else None)
    ui.click(".v-dialog--active button:has-text('Confirm'), .v-overlay--active button:has-text('Confirm')")
    for _ in range(3000):  # the page deletes the selection one request at a time
        if len(done) >= selected:
            break
        ui.page.wait_for_timeout(100)
    ui.settle(500)
    return selected


def row(name):
    """Selector of the data-table row whose first text cell is exactly `name`."""
    return f"table tbody tr:has(td:text-is('{name}'))"


def choose_in_dialog_autocomplete(ui, option, nth=-1):
    """Open the dialog's (last, by default) autocomplete and click `option` in its menu."""
    ui.click(f".v-dialog--active .v-autocomplete >> nth={nth}")
    ui.page.wait_for_timeout(300)
    ui.click(f".menuable__content__active .v-list-item:has-text('{option}'), "
             f".v-overlay--active .v-list-item:has-text('{option}')")
    ui.page.wait_for_timeout(200)


def set_food_label(ui, food, label):
    """Foods table: the row's edit button > Food Label > `label` > Save (4 actions)."""
    save = ui.page.locator(".v-dialog--active button:has-text('Save')").first
    for _ in range(3):  # a click right after the previous dialog closed is sometimes dropped
        ui.click(f"{row(food)} button >> nth=-2")
        try:
            save.wait_for(state="visible", timeout=2500)
            break
        except Exception:
            continue
    save.wait_for(state="visible")
    choose_in_dialog_autocomplete(ui, label)
    with ui.page.expect_response(lambda r: r.request.method == "PUT", timeout=10000):
        ui.click(".v-dialog--active button:has-text('Save')")
    ui.page.wait_for_selector(".v-dialog--active", state="detached", timeout=10000)
