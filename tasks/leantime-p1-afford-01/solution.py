"""Scripted GUI path (no duplicate action): for each of the 4 originals, read it once (open,
copy the description), then for each of "QA: " and "Docs: " add a new To-Do and re-enter
title, description, tags, milestone and assignee, Save & Close. 8 copies in all."""

from _leantime import add_tag, set_select

MILESTONE = 16
SOURCES = [  # title, description, tags, editorId
    ("Offline sync", "Queue edits made without a connection and replay them in order when the app is back online.", ["sync", "backend"], 3),
    ("Dark mode", "Follow the system appearance setting and add a manual override under Settings.", ["ui", "design"], 2),
    ("Push notification settings", "Let users pick which events send a push notification, per project.", ["notifications", "settings"], 4),
    ("In-app feedback form", "Short form under Help that sends a message and the app version to the support inbox.", ["support"], 2),
]
PREFIXES = ["QA: ", "Docs: "]


def new_todo(ui, title, desc, tags, editor):
    ui.click("button:has-text('New')")
    ui.click("a.ticketModal:has-text('Add To-Do'):visible")
    ui.page.wait_for_selector("input[name=headline]:visible")
    ui.settle(1500)
    ui.fill("input[name=headline]:visible", title)
    ui._count(2)  # click into the description, paste
    ui.page.locator(".nyroModalCont .ProseMirror:visible").first.click()
    ui.page.keyboard.type(desc)
    set_select(ui, ".nyroModalCont #editorId", editor)
    for tag in tags:
        add_tag(ui, tag)
    set_select(ui, ".nyroModalCont select[name=milestoneid]", MILESTONE)
    ui.click("[name=saveAndCloseTicket][type=submit]:visible")
    ui.settle(2000)


def solve(ui):
    ui.login()
    ui.switch_project("Mobile App")
    ui.click("a:has-text('To-Dos')")
    ui.settle()
    for title, desc, tags, editor in SOURCES:
        ui._count(3)  # open the original, select and copy its description, close it
        for prefix in PREFIXES:
            new_todo(ui, prefix + title, desc, tags, editor)
    return "8 To-Dos created by hand"
