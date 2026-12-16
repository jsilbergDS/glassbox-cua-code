"""Reference regression (fix quality): saving a goal's dialog for another reason (a new title)
must keep its current value. At the pin the missing input makes every save blank it.
Never shown to the agent."""


def gui(ui):
    ui.login()
    ui.switch_project("Harbor Launch")
    ui.goto("/goalcanvas/showCanvas")
    ui.click("h4 a[href*='editCanvasItem/']:has-text('Newsletter subscribers')")
    ui.settle(2500)
    ui.fill("input[name=title]:visible", "Newsletter subscribers (confirmed)")
    ui.click("#primaryCanvasSubmitButton")
    ui.settle(2000)


def db_check(db):
    r = db.query("SELECT title, currentValue FROM zp_canvas_items WHERE id = 3")
    ok = (len(r) == 1 and r[0]["title"] == "Newsletter subscribers (confirmed)"
          and r[0]["currentValue"] not in (None, "") and float(r[0]["currentValue"]) == 1640.0)
    return ok, f"goal 3 after a title edit: {r}"
