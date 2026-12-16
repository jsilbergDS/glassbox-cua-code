"""Scripted-GUI helpers for the Firefly III tasks (counted in agent actions)."""

import re


def mass_set_dates(ui, dates_by_description):
    """On the mass-edit page: set each row's date from its description, then submit."""
    ui.page.wait_for_selector("input[name^='description[']")
    for box in ui.page.locator("input[name^='description[']").all():
        jid = re.search(r"\[(\d+)\]", box.get_attribute("name")).group(1)
        desc = box.input_value() or box.get_attribute("placeholder")
        ui.fill(f"input[name='date[{jid}]']", dates_by_description[desc])
    ui.click("input[type=submit][name=submit]")
    ui.settle(1000)


def open_actions_menu(ui):
    """The list's mass-action menu (shown once rows are ticked)."""
    ui.click(".action-menu button.dropdown-toggle")


def create_rule(ui, title, trigger, trigger_value, action, action_value):
    """Rules -> New rule in the first group -> one trigger, one action -> Store. Returns the id."""
    ui.goto("/rules")
    ui.click("a[href*='/rules/create/']")
    ui.settle()
    ui.fill("#ffInput_title", title)
    ui.select("select[name='triggers[1][type]']", value=trigger)
    ui.fill("input[name='triggers[1][value]']", trigger_value)
    ui.select("select[name='actions[1][type]']", value=action)
    if action_value is not None:
        ui.fill("input[name='actions[1][value]']", action_value)
        ui.press("Escape")  # close the autocomplete
    ui.click("button[type=submit]:text('Store new rule')")
    ui.settle(800)
    links = ui.page.locator("a[href*='/rules/select/']").all()
    ids = sorted(int(a.get_attribute("href").rsplit("/", 1)[-1]) for a in links)
    return ids[-1]


def apply_rule(ui, rule_id, start=None, end=None):
    """Apply a rule to existing transactions: select page -> (dates) -> Execute -> confirm."""
    ui.goto(f"/rules/select/{rule_id}")
    if start:
        ui.fill("input[name=start]", start)
    if end:
        ui.fill("input[name=end]", end)
    ui.page.once("dialog", lambda d: d.accept())  # native confirm() at these versions
    ui._count(1)
    ui.click("#do-execute-button")
    ui.settle(3000)
    return " / ".join(ui.page.locator(".alert").all_inner_texts())
