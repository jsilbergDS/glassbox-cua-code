"""GUI evidence: open the goal and look for the Current Value field; if there is one, set it,
save, reload the board and read the goal card. failure_visible: no field, or the card
doesn't show 1250."""


def solve(ui):
    ui.login()
    ui.switch_project("Harbor Launch")
    ui.goto("/goalcanvas/showCanvas")
    ui.click("h4 a[href*='editCanvasItem/']:has-text('Monthly active users')")
    ui.settle(2500)
    field = ui.page.locator("input[name=currentValue]:visible")
    if field.count() == 0:
        labels = ui.page.locator(".nyroModalCont label").all_inner_texts()
        return {"failure_visible": True,
                "observed": f"goal dialog has no Current Value input (labels: {labels[:8]})"}
    ui.fill("input[name=currentValue]:visible", "1250")
    ui.click("#primaryCanvasSubmitButton")
    ui.settle(2000)
    ui.goto("/goalcanvas/showCanvas")
    card = ui.page.locator(".ticketBox", has=ui.page.locator("a:has-text('Monthly active users')")).first.inner_text()
    ok = "1250" in card.replace(",", "")
    return {"failure_visible": not ok, "observed": f"card after reload: {' '.join(card.split())[:160]!r}"}
