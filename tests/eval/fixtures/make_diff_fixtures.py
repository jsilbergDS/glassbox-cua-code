"""Regenerate tests/eval/fixtures/diffs/*.diff and fixtures/snapshot/ from (old, new) pairs.

Each case below is a hand-written before/after pair; git produces the unified diff
(with `index` lines dropped) and the "old" side is written to the snapshot tree so
tests can run eval/diff.py in full-file mode too.

Usage: python tests/eval/fixtures/make_diff_fixtures.py tests/eval/fixtures
"""
import shutil, subprocess, sys, tempfile, textwrap
from pathlib import Path

OUT = Path(sys.argv[1])  # tests/eval/fixtures
DIFFS = OUT / "diffs"
SNAP = OUT / "snapshot"

def d(s):
    return textwrap.dedent(s).lstrip("\n")

TICKET_SERVICE = d('''
<?php

namespace Leantime\\Domain\\Tickets\\Services;

use Illuminate\\Support\\Facades\\Log;

class Tickets
{
    /**
     * Move tickets to a new milestone and keep their assignee.
     *
     * @param array $ids     ticket ids
     * @param int   $target  milestone id
     * @return int number of moved tickets
     */
    public function bulkMove(array $ids, int $target, ?int $assignee): int
    {
        $moved = 0;
        foreach ($ids as $id) {
            $ticket = $this->repo->getTicket($id);
            // Skip tickets the user cannot edit.
            if (! $this->canEdit($ticket)) {
                continue;
            }
            $ticket->milestoneid = $target;
            if ($assignee !== null) {
                $ticket->editorId = $assignee;
            }
            $this->repo->save($ticket);
            $moved++;
        }
        return $moved;
    }

    public function overdue(array $tickets, int $now): array
    {
        return array_filter($tickets, fn ($t) => $t->dateToFinish < $now);
    }
}
''')

def edit(s, *pairs):
    for a, b in pairs:
        assert s.count(a) == 1, a
        s = s.replace(a, b)
    return s

LONG_DOC = d('''
<?php

namespace FireflyIII\\Support;

class Amount
{
    /**
     * Format an amount for display.
     *
     * Line three of a long docblock.
     * Line four of a long docblock.
     * Line five of a long docblock.
     * Line six of a long docblock.
     * Line seven of a long docblock.
     * Line eight of a long docblock.
     * Line nine of a long docblock.
     * Line ten of a long docblock.
     * Line eleven of a long docblock.
     */
    public function format(string $amount): string
    {
        return number_format((float) $amount, 2);
    }
}
''')

PY = d('''
import logging

logger = logging.getLogger(__name__)


class PartQueue:
    def __init__(self, items):
        self.items = list(items)

    def low_stock(self, threshold):
        # Parts at or below the threshold need reordering.
        out = []
        for part in self.items:
            if part.quantity <= threshold:
                out.append(part)
        return out

    def drain(self):
        while self.items:
            part = self.items.pop()
            self.ship(part)
''')

JS = d('''
import { api } from "./api";

// Keep the board in sync with the server.
export function moveCards(cards, column) {
  const moved = [];
  for (const card of cards) {
    if (card.column !== column) {
      card.column = column;
      moved.push(card);
    }
  }
  return api.save(moved);
}

export const isOverdue = (card, now) => card.due < now;
''')

GO = d('''
package budget

import (
	"log"
	"time"
)

// Overspent reports whether spending exceeds the limit.
func Overspent(spent, limit int64) bool {
	return spent > limit
}

func Expire(b *Budget, now time.Time) {
	if b.End.Before(now) {
		b.Active = false
	}
	log.Printf("checked budget %d", b.ID)
}
''')

TWIG = d('''
{% extends "base.twig" %}
{# Ticket list for one milestone #}
{% block content %}
<table class="tickets">
  {% for t in tickets %}
  <tr>
    <td>{{ t.headline }}</td>
    <td><button class="move" data-id="{{ t.id }}">Move</button></td>
  </tr>
  {% endfor %}
</table>
{% endblock %}
''')

TPL = d('''
<?php
    $tickets = $tpl->get('tickets');
?>
<div class="ticket-list">
    <!-- one row per ticket -->
    <?php foreach ($tickets as $t) { ?>
        <div class="row"><?php echo $tpl->escape($t->headline); ?></div>
    <?php } ?>
    <button id="bulk-move" title="Move selected">Move</button>
</div>
''')

BLADE = d('''
@extends('layouts.app')
{{-- Transaction list --}}
@section('content')
<ul>
  @foreach ($journals as $j)
    <li>{{ $j->description }} <span>{{ $j->amount }}</span></li>
  @endforeach
</ul>
@endsection
''')

ROUTES = d('''
<?php

use Illuminate\\Support\\Facades\\Route;

Route::get('/transactions', [TransactionController::class, 'index']);
Route::post('/transactions/{id}/split', [TransactionController::class, 'split']);
''')

CASES = {}

def case(name, old_files, new_files):
    CASES[name] = (old_files, new_files)

P = "app/Domain/Tickets/Services/Tickets.php"

# 1. comment-only (docblock + line comment, PHP)
case("php_comment_only", {P: TICKET_SERVICE}, {P: edit(TICKET_SERVICE,
    ("     * Move tickets to a new milestone and keep their assignee.",
     "     * Move tickets to another milestone, keeping the assignee."),
    ("// Skip tickets the user cannot edit.", "// Skip tickets the current user may not edit.\n            # (read-only projects included)"))})
# 2. whitespace-only (reindent, spacing, blank lines)
case("php_whitespace_only", {P: TICKET_SERVICE}, {P: edit(TICKET_SERVICE,
    ("        $moved = 0;\n", "        $moved=0;\n\n"),
    ("            $ticket->milestoneid = $target;", "            $ticket->milestoneid    =    $target;"),
    ("        return array_filter($tickets, fn ($t) => $t->dateToFinish < $now);",
     "        return array_filter(\n            $tickets,\n            fn ($t) => $t->dateToFinish < $now\n        );"))})
# 3. log-only
case("php_log_only", {P: TICKET_SERVICE}, {P: edit(TICKET_SERVICE,
    ("            $ticket = $this->repo->getTicket($id);\n",
     "            $ticket = $this->repo->getTicket($id);\n            Log::debug(sprintf('bulkMove: ticket %d', $ticket->getId()), ['target' => $target]);\n"),
    ("            $moved++;\n", "            $moved++;\n            app('log')->info('moved', ['count' => count($ids)]);\n"))})
# 4. one-character condition flip
case("php_condition_flip", {P: TICKET_SERVICE}, {P: edit(TICKET_SERVICE,
    ("$t->dateToFinish < $now", "$t->dateToFinish <= $now"))})
# 5. log with a side effect in its arguments
case("php_log_side_effect", {P: TICKET_SERVICE}, {P: edit(TICKET_SERVICE,
    ("            $moved++;\n", "            Log::info('moved ' . $moved++);\n"))})
# 6. log added as the body of a brace-less if (changes what the if guards)
PL = "app/Domain/Tickets/Services/TicketsLegacy.php"
case("php_log_changes_control_flow", {PL: TICKET_SERVICE.replace(
        "            if (! $this->canEdit($ticket)) {\n                continue;\n            }",
        "            if (! $this->canEdit($ticket))\n                continue;")},
    {PL: TICKET_SERVICE.replace(
        "            if (! $this->canEdit($ticket)) {\n                continue;\n            }",
        "            if (! $this->canEdit($ticket))\n                Log::debug('cannot edit');\n                continue;")})
# 7. commenting code out is behavior-changing
case("php_comment_out_code", {P: TICKET_SERVICE}, {P: edit(TICKET_SERVICE,
    ("                $ticket->editorId = $assignee;", "                // $ticket->editorId = $assignee;"))})
# 8. edit deep inside a long docblock (hunk has no /** or */)
D = "app/Support/Amount.php"
case("php_long_docblock", {D: LONG_DOC}, {D: edit(LONG_DOC,
    ("     * Line seven of a long docblock.", "     * Line seven, reworded."))})
# 9. template change (Twig): visible text/attribute
T = "resources/views/tickets/list.twig"
case("twig_template_change", {T: TWIG}, {T: edit(TWIG,
    ('<button class="move" data-id="{{ t.id }}">Move</button>',
     '<button class="move" data-id="{{ t.id }}" aria-label="Move ticket">Move</button>'))})
case("twig_comment_only", {T: TWIG}, {T: edit(TWIG,
    ("{# Ticket list for one milestone #}", "{# Ticket list for a single milestone.\n   Rendered by TicketsController::list. #}\n<!-- rows below -->"))})
case("twig_whitespace", {T: TWIG}, {T: edit(TWIG, ("  <tr>\n", "    <tr>\n"))})
# 10. plain PHP template
TP = "app/Domain/Tickets/Templates/showAll.tpl.php"
case("php_template_change", {TP: TPL}, {TP: edit(TPL,
    ('<button id="bulk-move" title="Move selected">Move</button>',
     '<button id="bulk-move" title="Move selected" style="display:block">Move</button>'))})
case("php_template_comment", {TP: TPL}, {TP: edit(TPL,
    ("<!-- one row per ticket -->", "<!-- one row per ticket, escaped -->"),
    ("    $tickets = $tpl->get('tickets');", "    // all tickets for the current view\n    $tickets = $tpl->get('tickets');"))})
# 11. Blade
B = "resources/views/transactions/index.blade.php"
case("blade_comment_only", {B: BLADE}, {B: edit(BLADE, ("{{-- Transaction list --}}", "{{-- Transaction list (v1 UI) --}}"))})
case("blade_template_change", {B: BLADE}, {B: edit(BLADE, ("<span>{{ $j->amount }}</span>", "<span>{!! $j->amount !!}</span>"))})
# 12. new route + new controller file
R = "routes/web.php"
case("new_route", {R: ROUTES}, {R: ROUTES + "Route::post('/transactions/bulk-delete', [TransactionController::class, 'bulkDelete']);\n",
    "app/Http/Controllers/BulkController.php": "<?php\n\nclass BulkController\n{\n    public function run() { return true; }\n}\n"})
# 13. Python
PP = "mealie/services/queue.py"
case("python_comment_only", {PP: PY}, {PP: edit(PY,
    ("        # Parts at or below the threshold need reordering.", "        # Parts at/below threshold need reordering.  # see #412"))})
case("python_log_only", {PP: PY}, {PP: edit(PY,
    ("            part = self.items.pop()\n", "            part = self.items.pop()\n            logger.debug(\"shipping %s\", part.pk, extra={\"queue\": len(self.items)})\n"))})
case("python_condition_flip", {PP: PY}, {PP: edit(PY, ("part.quantity <= threshold", "part.quantity < threshold"))})
case("python_reindent_changes_block", {PP: PY}, {PP: edit(PY,
    ("            if part.quantity <= threshold:\n                out.append(part)\n        return out",
     "            if part.quantity <= threshold:\n                out.append(part)\n            return out"))})
# 14. JS
J = "web/src/board.js"
case("js_comment_only", {J: JS}, {J: edit(JS, ("// Keep the board in sync with the server.", "/* Keep the board in sync with the server. */"))})
case("js_log_only", {J: JS}, {J: edit(JS, ("      moved.push(card);\n", "      moved.push(card);\n      console.log(`moved ${card.id}`);\n"))})
case("js_condition_flip", {J: JS}, {J: edit(JS, ("card.column !== column", "card.column != column"))})
# 15. Go
G = "internal/budget/budget.go"
case("go_whitespace_only", {G: GO}, {G: edit(GO, ("\treturn spent > limit", "\treturn spent  >  limit\n"))})
case("go_log_only", {G: GO}, {G: edit(GO, ('\tlog.Printf("checked budget %d", b.ID)', '\tlog.Printf("checked budget %d (active=%v)", b.ID, b.Active)'))})
case("go_condition_flip", {G: GO}, {G: edit(GO, ("return spent > limit", "return spent >= limit"))})
# 16. mixed: one file comment-only, one with a real change
case("mixed_two_files", {P: TICKET_SERVICE, G: GO}, {P: edit(TICKET_SERVICE,
    ("// Skip tickets the user cannot edit.", "// Skip read-only tickets.")), G: edit(GO, ("return spent > limit", "return spent >= limit"))})
# 17. unknown file type
case("unknown_file_type", {"config/app.yaml": "debug: false\n"}, {"config/app.yaml": "debug: true\n"})
# 18. deletion
case("file_deleted", {R: ROUTES}, {})


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def build():
    DIFFS.mkdir(parents=True, exist_ok=True)
    if SNAP.exists():
        shutil.rmtree(SNAP)
    for name, (old, new) in CASES.items():
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            git(repo, "init", "-q")
            git(repo, "config", "user.email", "x@x"); git(repo, "config", "user.name", "x")
            for p, c in old.items():
                (repo / p).parent.mkdir(parents=True, exist_ok=True)
                (repo / p).write_text(c)
            git(repo, "add", "-A"); git(repo, "commit", "-qm", "old")
            for p in old:
                if p not in new:
                    (repo / p).unlink()
            for p, c in new.items():
                (repo / p).parent.mkdir(parents=True, exist_ok=True)
                (repo / p).write_text(c)
            git(repo, "add", "-A")
            out = git(repo, "diff", "--cached")
            out = "\n".join(l for l in out.split("\n") if not l.startswith("index ")) 
            (DIFFS / f"{name}.diff").write_text(out)
        for p, c in old.items():
            dest = SNAP / p
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                assert dest.read_text() == c, p
            dest.write_text(c)

build()
print("wrote", len(CASES), "cases")
