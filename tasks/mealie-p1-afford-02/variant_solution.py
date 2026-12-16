"""Variant with the reference feature: Foods, Rows per page > All, tick the 25 dairy foods,
Actions > Assign Label > Dairy > Confirm."""
from _mealie import choose_in_dialog_autocomplete, login, row, show_all_rows, visit

DAIRY = ["milk", "butter", "cheddar", "parmesan", "mozzarella", "feta", "gouda", "brie", "ricotta",
         "cream cheese", "sour cream", "heavy cream", "yogurt", "greek yogurt", "buttermilk",
         "mascarpone", "cottage cheese", "condensed milk", "evaporated milk", "goat cheese",
         "blue cheese", "swiss cheese", "half-and-half", "whipped cream", "ghee"]


def solve(ui):
    login(ui)
    visit(ui, "/group/data/foods", ready="table tbody tr:has(button)", ms=1000)
    show_all_rows(ui)
    for food in DAIRY:
        ui.click(f"{row(food)} .v-simple-checkbox")
    ui.click(".v-card__actions button:has-text('Actions')")
    ui.page.wait_for_timeout(400)
    ui.click(".menuable__content__active .v-list-item:has-text('Assign Label')")
    ui.page.locator(".v-dialog--active button:has-text('Confirm')").first.wait_for(state="visible")
    choose_in_dialog_autocomplete(ui, "Dairy")
    ui.click(".v-dialog--active button:has-text('Confirm')")
    ui.page.wait_for_timeout(1500)
    ui.settle(2000)  # the page reloads itself after assigning
    return f"assigned Dairy to {len(DAIRY)} foods"
