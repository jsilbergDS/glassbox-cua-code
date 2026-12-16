"""Shared helpers for the leantime-p1-* scripted GUI paths (counted in agent actions)."""

import datetime as dt


def set_select(ui, selector, value):
    """Pick an option in a chosen.js-enhanced select (open the widget, choose: 2 actions)."""
    ui._count(2)
    ui.page.evaluate(
        "([s, v]) => { const el = document.querySelector(s); el.value = v;"
        " jQuery(el).trigger('chosen:updated').trigger('change'); }", [selector, str(value)])


def card_menu(ui, title, item_selector):
    """Open a Kanban card's "..." menu and click an item in it (2 actions)."""
    box = ui.page.locator(".ticketBox", has=ui.page.locator(f"a:text-is('{title}')")).first
    ui._count(2)
    box.locator("a.ticketDropDown").first.click()
    box.locator(item_selector).first.click()
    ui.settle(2000)


def open_ticket(ui, tid, page="/tickets/showAll"):
    """Click a To-Do's title to open its dialog (1 action)."""
    ui._count(1)
    ui.page.goto(f"{ui.base}{page}#/tickets/showTicket/{tid}")
    ui.page.wait_for_selector("input[name=headline]:visible")
    ui.settle(1500)


def add_tag(ui, tag):
    """Type a tag into the tags field and press Enter; look again and retype if it didn't stick."""
    for _ in range(3):
        ui.page.locator("#tags_tag:visible").first.wait_for()
        ui.fill("#tags_tag:visible", tag)
        ui.press("Enter")
        ui.page.wait_for_timeout(300)
        # The ticket may open in the nyroModal dialog or as a full page (afford-02's route).
        box = ui.page.locator(".nyroModalCont input#tags")
        if box.count() == 0:
            box = ui.page.locator("input#tags")
        value = box.first.input_value()
        if tag in [t.strip() for t in value.split(",")]:
            return
    raise RuntimeError(f"tag {tag!r} did not stick")


def us_date(d: dt.date) -> str:
    return d.strftime("%m/%d/%Y")
