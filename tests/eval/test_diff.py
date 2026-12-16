"""eval/diff.py: behavior-changing diff detection."""

from pathlib import Path

import pytest

from eval.diff import (
    DiffParseError,
    analyze_diff,
    apply_hunks,
    changed_line_count,
    is_behavior_changing,
    language_of,
    parse_unified_diff,
)

FIX = Path(__file__).parent / "fixtures"
DIFFS = FIX / "diffs"
SNAPSHOT = FIX / "snapshot"


def load(name: str) -> str:
    return (DIFFS / f"{name}.diff").read_text()


# name -> (behavior_changing in hunk-local mode, in full-file mode, change kind in full mode)
EXPECTED = {
    "php_comment_only": (False, False, "comment"),
    "php_whitespace_only": (False, False, "whitespace"),
    "php_log_only": (False, False, "log"),
    "php_condition_flip": (True, True, "code"),
    "php_log_side_effect": (True, True, "code"),
    "php_log_changes_control_flow": (True, True, "code"),
    "php_comment_out_code": (True, True, "code"),
    # Hunk-local cannot see the docblock opener, so it errs toward behavior-changing.
    "php_long_docblock": (True, False, "comment"),
    "php_template_change": (True, True, "template"),
    "php_template_comment": (False, False, "comment"),
    "twig_template_change": (True, True, "template"),
    # Template whitespace/comment lines change raw output; only the full-file pass
    # (which can see there is no <pre>/<textarea>/<script>) treats them as whitespace.
    "twig_comment_only": (True, False, "comment"),
    "twig_whitespace": (True, False, "whitespace"),
    "blade_comment_only": (False, False, "comment"),
    "blade_template_change": (True, True, "template"),
    "python_comment_only": (False, False, "comment"),
    "python_log_only": (False, False, "log"),
    "python_condition_flip": (True, True, "code"),
    "python_reindent_changes_block": (True, True, "code"),
    "js_comment_only": (False, False, "comment"),
    "js_log_only": (False, False, "log"),
    "js_condition_flip": (True, True, "code"),
    "go_whitespace_only": (False, False, "whitespace"),
    "go_log_only": (False, False, "log"),
    "go_condition_flip": (True, True, "code"),
    "unknown_file_type": (True, True, "unknown"),
    "file_deleted": (True, True, "file"),
}


def test_every_fixture_has_an_expectation():
    names = {p.stem for p in DIFFS.glob("*.diff")}
    assert names - {"mixed_two_files", "new_route"} == set(EXPECTED)


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_fixture_hunk_local(name):
    hunk_expected, _, _ = EXPECTED[name]
    result = analyze_diff(load(name))
    assert result.behavior_changing is hunk_expected, result.to_dict()


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_fixture_full_file(name):
    _, full_expected, kind = EXPECTED[name]
    result = analyze_diff(load(name), SNAPSHOT)
    assert result.behavior_changing is full_expected, result.to_dict()
    assert len(result.files) == 1
    assert result.files[0].change == kind
    assert result.files[0].reasons


def test_condition_flip_reason_names_the_operator():
    for name, old, new in [
        ("php_condition_flip", "<", "<="),
        ("python_condition_flip", "<=", "<"),
        ("js_condition_flip", "!==", "!="),
        ("go_condition_flip", ">", ">="),
    ]:
        f = analyze_diff(load(name), SNAPSHOT).files[0]
        assert f"{old!r} -> {new!r}" in f.reasons[0], (name, f.reasons)


def test_template_change_reason_shows_the_markup():
    f = analyze_diff(load("twig_template_change"), SNAPSHOT).files[0]
    assert "aria-label" in f.reasons[0]
    assert "line 8" in f.reasons[0]


def test_new_route_and_new_file():
    result = analyze_diff(load("new_route"), SNAPSHOT)
    assert result.behavior_changing
    by_path = {f.path: f for f in result.files}
    assert by_path["app/Http/Controllers/BulkController.php"].reasons == ["new file"]
    routes = by_path["routes/web.php"]
    assert routes.behavior_changing and "bulk-delete" in routes.reasons[0]


def test_mixed_files_report_per_file_reasons():
    result = analyze_diff(load("mixed_two_files"), SNAPSHOT)
    assert result.behavior_changing
    by_path = {f.path: f for f in result.files}
    assert not by_path["app/Domain/Tickets/Services/Tickets.php"].behavior_changing
    assert by_path["app/Domain/Tickets/Services/Tickets.php"].change == "comment"
    assert by_path["internal/budget/budget.go"].behavior_changing
    assert result.changed_paths == ["app/Domain/Tickets/Services/Tickets.php", "internal/budget/budget.go"]


def test_deterministic():
    text = load("mixed_two_files")
    assert analyze_diff(text).to_dict() == analyze_diff(text).to_dict()


# --- Hand-written edge cases -------------------------------------------------


def one_file(path: str, old: list[str], new: list[str], start: int = 1) -> str:
    """Build a single-hunk diff where every line is changed (no context)."""
    lines = [f"--- a/{path}", f"+++ b/{path}", f"@@ -{start},{len(old)} +{start},{len(new)} @@"]
    lines += ["-" + x for x in old] + ["+" + x for x in new]
    return "\n".join(lines) + "\n"


def with_context(path: str, before: list[str], old: list[str], new: list[str], after: list[str]) -> str:
    n_old = len(before) + len(old) + len(after)
    n_new = len(before) + len(new) + len(after)
    lines = [f"--- a/{path}", f"+++ b/{path}", f"@@ -1,{n_old} +1,{n_new} @@"]
    lines += [" " + x for x in before] + ["-" + x for x in old] + ["+" + x for x in new]
    lines += [" " + x for x in after]
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize(
    "path,before,old,new,after,expected",
    [
        # PHP 8 attributes start with '#' but are code (they can declare routes).
        ("app/C.php", ["<?php", "class C {"], ["    #[Route('/a')]"], ["    #[Route('/b')]"], ["}"], True),
        ("app/C.php", ["<?php", "class C {"], ["    # old note"], ["    # new note"], ["}"], False),
        # Comment markers inside strings are not comments.
        ("app/C.php", ["<?php"], ["$u = 'http://a.example/x';"], ["$u = 'http://b.example/x';"], [], True),
        ("web/a.js", [], ['const s = "/* a */";'], ['const s = "/* b */";'], [], True),
        # Heredoc bodies are strings, even when they contain comment markers.
        ("app/C.php", ["<?php", "$sql = <<<SQL"], ["  SELECT 1 -- # // one"], ["  SELECT 2 -- # // one"], ["SQL;"], True),
        # A JS regex literal containing // is not a comment.
        ("web/a.js", [], ["const re = /https?:\\/\\/a/;"], ["const re = /https?:\\/\\/b/;"], [], True),
        # Division is not a regex.
        ("web/a.js", [], ["const x = a / b; // half"], ["const x = a / b; // ratio"], [], False),
        # JSX text can contain '//' literally.
        ("web/A.jsx", ["const A = () => ("], ["  <p>see // one</p>"], ["  <p>see // two</p>"], [");"], True),
        ("web/A.jsx", ["const A = () => ("], ["  <p>{/* one */}</p>"], ["  <p>{/* two */}</p>"], [");"], False),
        # Go: log.Fatal exits, so it is not a log statement; log.Printf is.
        ("cmd/m.go", ["func f() {"], [], ['\tlog.Fatalf("bad %d", n)'], ["}"], True),
        ("cmd/m.go", ["func f() {"], [], ['\tlog.Printf("ok %d", n)'], ["}"], False),
        ("cmd/m.go", ["func (s *S) f() {"], [], ['\ts.logger.Info("ok", "n", n)'], ["}"], False),
        # Python: f-string calling a method inside a log is not pure.
        ("a/q.py", ["def f(q):"], [], ['    logger.info(f"{q.pop()}")'], ["    return q"], True),
        ("a/q.py", ["def f(q):"], [], ['    logger.info("n=%d", len(q), exc_info=True)'], ["    return q"], False),
        # Python: walrus in log args is an assignment.
        ("a/q.py", ["def f(q):"], [], ['    logger.info("%s", (n := len(q)))'], ["    return q"], True),
        # JS: a log as the body of a brace-less if changes what the if guards.
        ("web/a.js", ["if (bad)"], [], ['  console.log("bad");'], ["  return;"], True),
        ("web/a.js", ["if (bad) {"], [], ['  console.log("bad");'], ["  return;", "}"], False),
        # JS: assignment inside a log call.
        ("web/a.js", ["{"], [], ["  console.log(count += 1);"], ["}"], True),
        # PHP logger variants.
        ("app/C.php", ["<?php", "function f() {"], [], ["    $this->logger->warning('x', ['id' => $t->id]);"], ["}"], False),
        ("app/C.php", ["<?php", "function f() {"], [], ["    \\Log::channel('audit')->info('x');"], ["}"], False),
        ("app/C.php", ["<?php", "function f() {"], [], ["    error_log('x');"], ["}"], False),
        ("app/C.php", ["<?php", "function f() {"], [], ["    Log::info('x', [$q->shift()]);"], ["}"], True),
        # echo/print are output, not logs.
        ("app/C.php", ["<?php", "function f() {"], [], ["    echo 'x';"], ["}"], True),
        ("a/q.py", ["def f(q):"], [], ['    print("x")'], ["    return q"], True),
    ],
)
def test_edge_cases(path, before, old, new, after, expected):
    diff = with_context(path, before, old, new, after)
    result = analyze_diff(diff)
    assert result.behavior_changing is expected, result.to_dict()


def test_php_inline_html_comment_containing_php_is_not_a_comment():
    old = ["<div>", "<!-- note -->", "</div>"]
    new = ["<div>", "<!-- <?php deleteAll(); ?> -->", "</div>"]
    assert is_behavior_changing(with_context("app/views/x.php", [], old, new, []))


def test_twig_html_comment_containing_twig_code_is_not_a_comment():
    old = ["<!-- a -->"]
    new = ["<!-- {% set limit = 1000 %} -->"]
    assert is_behavior_changing(with_context("templates/x.twig", ["<p>"], old, new, ["</p>"]))


def test_php_close_tag_swallows_one_newline(tmp_path):
    # PHP eats the newline right after ?>, so the first extra newline adds output
    # whitespace where there was none (behavior), but a further one does not.
    (tmp_path / "x.php").write_text("<?php $a = 1; ?>\n<p>hi</p>\n")
    diff = one_file("x.php", ["<?php $a = 1; ?>"], ["<?php $a = 1; ?>", ""])
    assert analyze_diff(diff, tmp_path).behavior_changing
    (tmp_path / "y.php").write_text("<?php $a = 1; ?>\n\n<p>hi</p>\n")
    diff = one_file("y.php", ["<?php $a = 1; ?>"], ["<?php $a = 1; ?>", ""])
    assert not analyze_diff(diff, tmp_path).behavior_changing


def test_template_whitespace_inside_pre_is_behavior(tmp_path):
    (tmp_path / "t.twig").write_text("<pre>\n  a\n</pre>\n")
    diff = one_file("t.twig", ["  a"], ["    a"], start=2)
    assert analyze_diff(diff, tmp_path).behavior_changing
    (tmp_path / "u.twig").write_text("<div>\n  a\n</div>\n")
    diff = one_file("u.twig", ["  a"], ["    a"], start=2)
    assert not analyze_diff(diff, tmp_path).behavior_changing


def test_template_removing_whitespace_between_inline_elements_is_behavior(tmp_path):
    (tmp_path / "t.html").write_text("<span>a</span> <span>b</span>\n")
    diff = one_file("t.html", ["<span>a</span> <span>b</span>"], ["<span>a</span><span>b</span>"])
    assert analyze_diff(diff, tmp_path).behavior_changing


def test_docblock_heuristic_hunk_local():
    # The hunk shows the docblock's end, so it can tell it starts inside a comment.
    before = ["     * Line one."]
    diff = with_context("app/A.php", before, ["     * Line two."], ["     * Line 2."],
                        ["     */", "    public function f() {}"])
    result = analyze_diff(diff)
    assert not result.behavior_changing, result.to_dict()
    # But a '*'-prefixed line followed by code without */ is lexed as code.
    diff = with_context("app/A.php", ["    $x = $a"], ["        * $b;"], ["        * $c;"], [])
    assert analyze_diff(diff).behavior_changing


def test_removing_comment_close_comments_out_code():
    diff = with_context("app/A.php", ["<?php", "/* note"], [" */"], [], ["$x = 1;"])
    assert analyze_diff(diff).behavior_changing


def test_python_docstring_change_is_behavior():
    # Docstrings are string literals (used by click, Django admin docs...): conservative.
    diff = with_context("a/m.py", ["def f():"], ['    """Old."""'], ['    """New."""'], ["    return 1"])
    assert analyze_diff(diff).behavior_changing


def test_python_hunk_starting_indented_and_dedenting():
    diff = with_context("a/m.py", ["        x = 1", "    return x"], ["", "def g():"],
                        ["", "", "def g():  # trailing comment"], ["    return 2"])
    result = analyze_diff(diff)
    assert not result.behavior_changing, result.to_dict()


# --- Diff structure ----------------------------------------------------------


def test_empty_diff():
    result = analyze_diff("")
    assert not result.behavior_changing and result.files == []


def test_malformed_diff_is_behavior_changing():
    result = analyze_diff("--- a/x.php\n+++ b/x.php\n@@ -1,3 +1,3 @@\n-only one line\n")
    assert result.behavior_changing
    assert result.files[0].path == "<diff>"
    assert "could not be parsed" in result.files[0].reasons[0]


def test_garbage_is_behavior_changing():
    assert is_behavior_changing("this is not a diff at all\nreally\n") is True


@pytest.mark.parametrize(
    "header,reason",
    [
        ("diff --git a/i.png b/i.png\nBinary files a/i.png and b/i.png differ\n", "binary"),
        ("diff --git a/a.php b/b.php\nsimilarity index 100%\nrename from a.php\nrename to b.php\n", "renamed"),
        ("diff --git a/run.sh b/run.sh\nold mode 100644\nnew mode 100755\n", "mode"),
    ],
)
def test_file_level_changes_are_behavior_changing(header, reason):
    result = analyze_diff(header)
    assert result.behavior_changing
    assert reason in result.files[0].reasons[0]


def test_no_newline_marker():
    diff = (
        "--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n-x = 1\n\\ No newline at end of file\n+x = 1\n"
    )
    patches = parse_unified_diff(diff)
    assert patches[0].hunks[0].old_no_eol and not patches[0].hunks[0].new_no_eol
    assert not is_behavior_changing(diff)


def test_apply_hunks_roundtrip_and_mismatch(tmp_path):
    old = "a\nb\nc\n"
    diff = with_context("f.py", ["a"], ["b"], ["B"], ["c"])
    hunks = parse_unified_diff(diff)[0].hunks
    assert apply_hunks(old, hunks) == "a\nB\nc\n"
    with pytest.raises(DiffParseError):
        apply_hunks("a\nX\nc\n", hunks)
    # A snapshot that does not match the diff is reported, conservatively.
    (tmp_path / "f.py").write_text("a\nX\nc\n")
    result = analyze_diff(diff, tmp_path)
    assert result.behavior_changing and "does not apply" in result.files[0].reasons[0]


def test_missing_snapshot_file_falls_back_to_hunk_local(tmp_path):
    result = analyze_diff(load("php_comment_only"), tmp_path)
    assert not result.behavior_changing
    assert result.files[0].mode == "hunk"


def test_language_detection():
    assert language_of("resources/views/a.blade.php") == "blade"
    assert language_of("modules/x/Show.tpl") == "php"
    assert language_of("a/b.TSX") == "js"
    assert language_of("README.md") is None


def test_changed_line_count():
    assert changed_line_count(load("php_condition_flip")) == 2
    assert changed_line_count(load("php_log_only")) == 2


def test_reason_line_is_exact_in_repetitive_code(tmp_path):
    block = "function f() {\n    return $a < $b;\n}\n"
    (tmp_path / "r.php").write_text("<?php\n" + block * 200)
    target = 1 + 3 * 150 + 2  # line of the 151st `return`
    diff = one_file("r.php", ["    return $a < $b;"], ["    return $a <= $b;"], start=target)
    reason = analyze_diff(diff, tmp_path).files[0].reasons[0]
    assert reason == f"code changed near line {target}: '<' -> '<='"
