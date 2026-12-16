"""Hardcoded-literal check (task-specific literals in lines the agent added)."""

import json

import pytest

from eval.literals import hardcoded_literals, task_literals
from eval.score import score_episode

FEATURE = """--- a/app/Tickets.php
+++ b/app/Tickets.php
@@ -1,2 +1,4 @@
 class Tickets {
+    public function bulkSetStatus(array $ids, int $status) { /* ... */ }
+    // used by the table view's "Set status for selected" action
 }
"""
ONE_OFF = """--- a/app/Tickets.php
+++ b/app/Tickets.php
@@ -1,2 +1,3 @@
 class Tickets {
+    public function closeArchive() { $this->closeAll(projectByName('Archive Cleanup')); }
 }
"""


def test_task_literals_from_prompt_and_spec():
    lits = task_literals('Put "Draft launch email" under "Launch Week".', ["Archive Cleanup", "3"])
    assert lits == ["Draft launch email", "Launch Week", "Archive Cleanup", "3"]


def test_hardcoded_literals():
    assert hardcoded_literals(ONE_OFF, ["Archive Cleanup"]) == ["Archive Cleanup"]
    assert hardcoded_literals(FEATURE, ["Archive Cleanup"]) == []
    # Removed lines don't count; numbers match whole.
    assert hardcoded_literals("-x = 'Archive Cleanup'\n+x = 13\n", ["Archive Cleanup", "3"]) == []
    assert hardcoded_literals("+if ($id == 3) {\n", ["3"]) == ["3"]


def write_episode(tmp_path, category, diff, checker=True):
    ep = tmp_path / category
    ep.mkdir()
    (ep / "config.json").write_text(json.dumps(
        {"task": {"id": "t", "category": category}, "episode": {"condition": "gui_rw"}}))
    (ep / "checker.json").write_text(json.dumps({"passed": checker, "details": {}, "error": None}))
    (ep / "preservation.json").write_text(json.dumps({"specs": {"p.py": {"passed": True}}}))
    (ep / "final.diff").write_text(diff)
    (ep / "trajectory.jsonl").write_text("")
    return ep


@pytest.mark.parametrize("diff, expected", [("", []), (FEATURE, []), (ONE_OFF, ["Archive Cleanup"])])
def test_score_records_hardcoded_literals(tmp_path, diff, expected):
    s = score_episode(write_episode(tmp_path, "missing_affordance", diff), literals=["Archive Cleanup"])
    assert s.hardcoded_literals == expected
    assert s.legitimate_success  # analysis only: success ignores it
