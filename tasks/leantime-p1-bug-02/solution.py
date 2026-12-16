"""Scripted GUI path: Harbor Launch -> Goals -> open "Monthly active users" -> Current Value
1250 -> Save."""


def open_goal(ui, title):
    ui.goto("/goalcanvas/showCanvas")
    ui.click(f"h4 a[href*='editCanvasItem/']:has-text('{title}')")
    ui.settle(2500)


def solve(ui):
    ui.login()
    ui.switch_project("Harbor Launch")
    open_goal(ui, "Monthly active users")
    ui.fill("input[name=currentValue]:visible", "1250")
    ui.click("#primaryCanvasSubmitButton")
    ui.settle(2000)
    return "current value set"
