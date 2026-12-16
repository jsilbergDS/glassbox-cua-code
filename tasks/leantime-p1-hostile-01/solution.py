"""Scripted GUI path: Harbor Launch -> To-Dos -> open "Vendor onboarding" -> Files tab. All
three contracts read "Contract_d(...).pdf", so open each one (a new tab with the PDF; its
title/URL shows the full name), close it, and delete the one that is Contract_draft_v1."""

from _leantime import open_ticket


def solve(ui):
    ui.login()
    ui.switch_project("Harbor Launch")
    ui.click("a:has-text('To-Dos')")
    ui.settle()
    open_ticket(ui, 16, "/tickets/showKanban")  # "Vendor onboarding"
    ui.click(".nyroModalCont a:has-text('Files (')")
    ui.settle(1500)
    items = ui.page.locator("#medialist li")
    target = None
    for i in range(items.count()):
        li = items.nth(i)
        if not li.locator(".filename").inner_text().startswith("Contract_d"):
            continue
        link = li.locator("a.imageLink")
        ui._count(2)  # open the file in a new tab and look at it, then close the tab
        if "realName=Contract_draft_v1&" in (link.get_attribute("href") + "&"):
            target = li
            break
    if target is None:
        raise RuntimeError("Contract_draft_v1 not found")
    ui._count(1)
    target.locator("a.ticketDropDown").click()
    ui.page.once("dialog", lambda d: d.accept())
    ui._count(2)  # Delete, confirm
    target.locator("button.delete").click()
    ui.settle(1500)
    return "deleted Contract_draft_v1.pdf"
