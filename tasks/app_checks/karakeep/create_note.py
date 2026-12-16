"""Preservation: a note typed into the bookmark grid's "new item" card is saved.

The simplest write through the app's own path (editor card -> tRPC createBookmark ->
drizzle). gui() runs in the solver container (it logs in with _karakeep.login, which allows for a
slow first page load); db_check() reads the DB host-side. Never shown to the agent.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solution_lib"))
from _karakeep import login  # noqa: E402

TEXT = "Preservation check note: buy rye flour"


def gui(ui):
    login(ui)
    ui.fill("textarea[name=text]", TEXT)
    ui.click("form:has(textarea[name=text]) button[type=submit]")
    ui.page.get_by_text(TEXT).first.wait_for(timeout=30_000)
    ui.settle(1000)


def db_check(db):
    rows = db.query("SELECT b.id FROM bookmarks b JOIN bookmarkTexts t ON t.id = b.id "
                    "WHERE t.text = ? AND b.type = 'text'", TEXT)
    return (len(rows) == 1, f"expected one note with the text '{TEXT}', got {rows}")
