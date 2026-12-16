"""Scripted GUI path without a copy action: read the source fieldset's fields (order and
Required) off its page, create the new fieldset, then add each field in that order (choose
it in the picker, tick Required where needed, Save). 40 fields."""

SOURCE, COPY = "Rack Server Build Sheet", "Rack Server Build Sheet 2027"


def copy_by_hand(ui, source, copy):
    ui.login()
    ui.goto("/fields")
    ui.settle(1500)
    ui.click(f"a:text-is('{source}')")
    ui.settle(1500)
    rows = ui.page.locator("table#sort tbody tr").evaluate_all(
        "rows => rows.map(r => [r.querySelector('td:nth-child(3)') ? r.querySelector('td:nth-child(3)').innerText.trim() : '',"
        " !!r.querySelector('form[action*=\"/optional\"]')])")
    ui.goto("/fields/fieldsets/create")
    ui.settle(1000)
    ui.fill("form input[name=name]:visible", copy)
    ui.press("Enter")
    ui.settle(1500)
    for name, required in rows:
        ui.select("form#ordering select[name=field_id]", label=name)
        if required:
            ui.click("form#ordering input[name=required]")
        ui.click("form#ordering button[type=submit]")
        ui.settle(600)
    return f"{len(rows)} fields added"


def solve(ui):
    return copy_by_hand(ui, SOURCE, COPY)
