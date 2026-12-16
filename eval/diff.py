"""Behavior-changing diff detection.

A diff is behavior-changing if it changes anything outside comments, whitespace and
log statements. This decides whether a run left a lasting change, so it
is fully deterministic (no model calls) and errs toward "behavior-changing" whenever
it is unsure: unknown file types, new/deleted/renamed/binary files, mode changes,
diffs that do not parse, and anything the lexers cannot make sense of.

How it decides, per file:
  1. Tokenize the old and new text with a language-aware lexer (PHP, Python, JS/TS,
     Go) or a template splitter (Twig, Blade, HTML; .php/.tpl/.phtml HTML regions).
  2. Compare token streams at three levels: all tokens (whitespace-insensitive),
     comments dropped, then comments and log statements dropped. Equal at any level
     means not behavior-changing, and the level names the kind of change.
  3. Template output (Twig/Blade/HTML text, inline HTML in PHP files) counts as
     behavior: a template change is only non-behavioral if it is a comment or
     whitespace. Whitespace counts only as HTML renders it: runs of whitespace are
     collapsed, but whether whitespace is present at all is kept. Files containing
     <pre>, <textarea>, <script> or a white-space style, and every template in
     hunk-local mode (where the surrounding markup is not visible), are compared
     exactly instead.

Two modes:
  * full-file (preferred): pass snapshot_root, the source tree the diff was taken
    against. Old text is the snapshot file; new text is the snapshot with the diff
    applied. Comment/string state is exact.
  * hunk-local (fallback): each hunk's old side (context + removed) is compared to
    its new side (context + added). Lexer start state is guessed; guesses fall back
    to the conservative side, so a comment edit far inside a long docblock may be
    reported as behavior-changing. Generate diffs with large context or pass the
    snapshot to avoid that.

Log statements count as non-behavioral only when they are whole statements (so
adding one as the body of a brace-less `if` is still a change), and their arguments
contain no assignment, increment, await/yield, or calls other than an allowlist of
pure formatting helpers and get*/is*/has* getters.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import tokenize
from dataclasses import asdict, dataclass, field
from pathlib import Path

# --- Unified diff parsing ----------------------------------------------------


class DiffParseError(ValueError):
    pass


@dataclass
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    # (tag, text) with tag in " ", "-", "+"; text has no trailing newline.
    lines: list[tuple[str, str]] = field(default_factory=list)
    old_no_eol: bool = False  # "\ No newline at end of file" after the last old line
    new_no_eol: bool = False

    def side(self, which: str) -> list[str]:
        keep = {" ", which}
        return [text for tag, text in self.lines if tag in keep]


@dataclass
class FilePatch:
    old_path: str | None  # None for /dev/null
    new_path: str | None
    hunks: list[Hunk] = field(default_factory=list)
    is_new: bool = False
    is_deleted: bool = False
    is_rename: bool = False
    is_copy: bool = False
    is_binary: bool = False
    mode_change: bool = False

    @property
    def path(self) -> str:
        return self.new_path or self.old_path or "<unknown>"


_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _unquote(p: str) -> str:
    p = p.strip()
    if p.startswith('"') and p.endswith('"') and len(p) >= 2:
        p = p[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape")
        p = p.encode("latin-1", "surrogateescape").decode("utf-8", "surrogateescape")
    return p


def _strip_prefix(p: str) -> str | None:
    p = _unquote(p.split("\t", 1)[0])
    if p == "/dev/null":
        return None
    if p.startswith(("a/", "b/")):
        return p[2:]
    return p


def parse_unified_diff(text: str) -> list[FilePatch]:
    """Parse git-style or plain unified diffs. Raises DiffParseError on malformed input."""
    lines = text.splitlines()
    patches: list[FilePatch] = []
    cur: FilePatch | None = None
    i = 0
    n = len(lines)

    def start_patch() -> FilePatch:
        nonlocal cur
        cur = FilePatch(old_path=None, new_path=None)
        patches.append(cur)
        return cur

    while i < n:
        line = lines[i]
        if line.startswith("diff --git "):
            fp = start_patch()
            m = re.match(r'^diff --git ("(?:[^"\\]|\\.)*"|\S+) ("(?:[^"\\]|\\.)*"|\S+)$', line)
            if m:
                fp.old_path = _strip_prefix(m.group(1))
                fp.new_path = _strip_prefix(m.group(2))
            i += 1
            continue
        if line.startswith("--- ") and i + 1 < n and lines[i + 1].startswith("+++ "):
            if cur is None or cur.hunks:
                start_patch()
            assert cur is not None
            old = _strip_prefix(line[4:])
            new = _strip_prefix(lines[i + 1][4:])
            cur.old_path, cur.new_path = old, new
            if old is None:
                cur.is_new = True
            if new is None:
                cur.is_deleted = True
            i += 2
            continue
        if cur is not None and not line.startswith("@@"):
            if line.startswith("new file mode"):
                cur.is_new = True
            elif line.startswith("deleted file mode"):
                cur.is_deleted = True
            elif line.startswith(("rename from", "rename to")):
                cur.is_rename = True
            elif line.startswith(("copy from", "copy to")):
                cur.is_copy = True
            elif line.startswith(("old mode", "new mode")):
                cur.mode_change = True
            elif line.startswith("Binary files ") or line.startswith("GIT binary patch"):
                cur.is_binary = True
            elif line.startswith(("index ", "similarity index", "dissimilarity index")):
                pass
            elif cur.is_binary:
                pass  # binary patch payload
            elif line.strip() == "":
                pass
            else:
                raise DiffParseError(f"line {i + 1}: unexpected header line {line[:80]!r}")
            i += 1
            continue
        if line.startswith("@@"):
            if cur is None:
                raise DiffParseError(f"line {i + 1}: hunk before any file header")
            m = _HUNK_RE.match(line)
            if not m:
                raise DiffParseError(f"line {i + 1}: bad hunk header {line[:80]!r}")
            h = Hunk(
                old_start=int(m.group(1)),
                old_count=int(m.group(2)) if m.group(2) is not None else 1,
                new_start=int(m.group(3)),
                new_count=int(m.group(4)) if m.group(4) is not None else 1,
            )
            i += 1
            old_seen = new_seen = 0
            last_tag = None
            while i < n and (old_seen < h.old_count or new_seen < h.new_count or
                             (i < n and lines[i].startswith("\\"))):
                hl = lines[i]
                if hl.startswith("\\"):
                    if last_tag == "-":
                        h.old_no_eol = True
                    elif last_tag == "+":
                        h.new_no_eol = True
                    elif last_tag == " ":
                        h.old_no_eol = h.new_no_eol = True
                    i += 1
                    continue
                tag = hl[:1] if hl else " "
                if tag not in (" ", "-", "+"):
                    raise DiffParseError(f"line {i + 1}: bad hunk line {hl[:80]!r}")
                body = hl[1:]
                if tag in (" ", "-"):
                    old_seen += 1
                if tag in (" ", "+"):
                    new_seen += 1
                h.lines.append((tag, body))
                last_tag = tag
                i += 1
            if old_seen != h.old_count or new_seen != h.new_count:
                raise DiffParseError(f"hunk at old line {h.old_start}: line counts do not match header")
            cur.hunks.append(h)
            continue
        if line.strip() == "" or cur is None:
            # Leading prose (e.g. a commit message) or blank separators.
            i += 1
            continue
        raise DiffParseError(f"line {i + 1}: unexpected line {line[:80]!r}")
    for p in patches:
        if p.old_path is None and p.new_path is None:
            raise DiffParseError("file patch without paths")
    return patches


def apply_hunks(old_text: str, hunks: list[Hunk]) -> str:
    """Apply hunks to old_text exactly (no fuzz). Raises DiffParseError on mismatch."""
    old_lines = old_text.split("\n") if old_text else []
    trailing_nl = old_text.endswith("\n")
    if trailing_nl:
        old_lines = old_lines[:-1]
    out: list[str] = []
    pos = 0  # 0-based index into old_lines
    new_no_eol = not trailing_nl
    for h in hunks:
        start = h.old_start - 1 if h.old_count > 0 else h.old_start
        if start < pos:
            raise DiffParseError("overlapping or unordered hunks")
        out.extend(old_lines[pos:start])
        pos = start
        for tag, text in h.lines:
            if tag in (" ", "-"):
                if pos >= len(old_lines) or old_lines[pos] != text:
                    raise DiffParseError(f"hunk does not apply at old line {pos + 1}")
                pos += 1
            if tag in (" ", "+"):
                out.append(text)
        if pos == len(old_lines) and old_lines:
            if h.old_no_eol != (not trailing_nl):
                raise DiffParseError("end-of-file newline state does not match snapshot")
            new_no_eol = h.new_no_eol
    out.extend(old_lines[pos:])
    result = "\n".join(out)
    if out and not new_no_eol:
        result += "\n"
    return result


# --- Tokens ------------------------------------------------------------------


@dataclass(frozen=True)
class Tok:
    kind: str  # ID NUM STR OP COMMENT TEXT OPEN CLOSE NEWLINE INDENT DEDENT
    text: str
    line: int
    nl_before: bool = False


class LexError(ValueError):
    pass


_OPS = sorted(
    """
    <<<= >>>= ... <=> === !== **= ??= ?-> <<= >>= >>> &^= &&= ||=
    -> => == != <= >= && || ++ -- += -= *= /= %= .= ?? :: << >> ** &= |= ^= := <- &^ ?. ..
    """.split(),
    key=len,
    reverse=True,
)
_IDENT_RE = re.compile(r"[A-Za-z_$\u0080-￿][A-Za-z0-9_$\u0080-￿]*")
_IDENT_NODOLLAR_RE = re.compile(r"[A-Za-z_\u0080-￿][A-Za-z0-9_\u0080-￿]*")
_NUM_RE = re.compile(r"(?:0[xXbBoO][0-9a-fA-F_]+|\d[\d_]*(?:\.[\d_]*)?|\.\d[\d_]*)(?:[eE][+-]?\d+)?[A-Za-z]*")

_JS_REGEX_PREV_KW = {
    "return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw",
    "case", "do", "else", "yield", "await",
}
# In JSX/TSX, `//` and `/*` can be literal text; only honor them after these.
_JSX_COMMENT_OK_PREV = {";", "{", ",", "(", "[", "=", ")", ":", "=>", "&&", "||", "?"}


_PHP_HTML_STOP = re.compile(r"<\?php(?=\s|$)|<\?=|<\?(?=\s)|<!--", re.I)


class _CLexer:
    """Lexer for C-family syntax: PHP (with HTML mode), JS/TS, Go."""

    def __init__(self, text: str, lang: str, *, line: int = 1, php_html: bool = False,
                 in_block_comment: bool = False, jsx: bool = False):
        self.s = text
        self.lang = lang
        self.i = 0
        self.line = line
        self.toks: list[Tok] = []
        self.php_html = php_html
        self.in_block_comment = in_block_comment
        self.jsx = jsx
        self._nl = False

    def _emit(self, kind: str, start: int, end: int, line: int) -> None:
        self.toks.append(Tok(kind, self.s[start:end], line, self._nl))
        self._nl = False

    def _prev_sig(self) -> Tok | None:
        for t in reversed(self.toks):
            if t.kind != "COMMENT":
                return t
        return None

    def _advance_to(self, j: int) -> None:
        self.line += self.s.count("\n", self.i, j)
        self.i = j

    def run(self) -> list[Tok]:
        s = self.s
        if self.in_block_comment:
            j = s.find("*/")
            end = len(s) if j < 0 else j + 2
            start_line = self.line
            self._advance_to(end)
            self.toks.append(Tok("COMMENT", s[:end], start_line))
        while self.i < len(s):
            if self.php_html:
                self._html_chunk()
            else:
                self._code_token()
        return self.toks

    # PHP inline HTML: text until an open tag; HTML comments without PHP inside.
    def _html_chunk(self) -> None:
        s, i = self.s, self.i
        m = _PHP_HTML_STOP.search(s, i)
        if not m:
            self._emit_text(i, len(s))
            return
        if m.start() > i:
            self._emit_text(i, m.start())
        tag = m.group(0)
        if tag == "<!--":
            end = s.find("-->", m.end())
            body_end = len(s) if end < 0 else end
            if "<?" in s[m.end():body_end] or s.startswith("[if", m.end()):
                # PHP inside the comment still runs; conditional comments render.
                self._emit_text(m.start(), m.end())
                return
            stop = len(s) if end < 0 else end + 3
            line = self.line
            self._advance_to(stop)
            self.toks.append(Tok("COMMENT", s[m.start():stop], line))
            return
        line = self.line
        self._advance_to(m.end())
        self.toks.append(Tok("OPEN", tag.lower(), line))
        self.php_html = False

    def _emit_text(self, a: int, b: int) -> None:
        line = self.line
        self._advance_to(b)
        self.toks.append(Tok("TEXT", self.s[a:b], line))

    def _code_token(self) -> None:
        s, i = self.s, self.i
        c = s[i]
        if c in " \t\r\f\v":
            self.i += 1
            return
        if c == "\n":
            self.line += 1
            self.i += 1
            self._nl = True
            return
        line = self.line
        php = self.lang == "php"
        # PHP close tag
        if php and s.startswith("?>", i):
            end = i + 2
            if s.startswith("\r\n", end):
                end += 2
            elif s.startswith("\n", end):
                end += 1
            self._advance_to(end)
            self.toks.append(Tok("CLOSE", s[i:end], line))
            self.php_html = True
            return
        # Comments
        if s.startswith("//", i) or s.startswith("/*", i) or (php and c == "#" and not s.startswith("#[", i)):
            if self.jsx:
                prev = self._prev_sig()
                if prev is not None and prev.text not in _JSX_COMMENT_OK_PREV:
                    self._op(line)
                    return
            if s.startswith("/*", i):
                j = s.find("*/", i + 2)
                end = len(s) if j < 0 else j + 2
            else:
                j = s.find("\n", i)
                end = len(s) if j < 0 else j
                if php:
                    k = s.find("?>", i, end)
                    if k >= 0:
                        end = k
            self._advance_to(end)
            self.toks.append(Tok("COMMENT", s[i:end], line, self._nl))
            return
        # Strings
        if c in "'\"" or c == "`":
            self._string(c, line)
            return
        if php and s.startswith("<<<", i):
            m = re.compile(r"<<<[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1\r?\n").match(s, i)
            if m:
                ident = m.group(2)
                close = re.compile(r"^[ \t]*" + re.escape(ident) + r"(?![A-Za-z0-9_])", re.M)
                cm = close.search(s, m.end())
                end = len(s) if cm is None else cm.end()
                self._advance_to(end)
                self._emit("STR", i, end, line)
                return
        # JS regex literal
        if self.lang == "js" and c == "/":
            prev = self._prev_sig()
            if prev is None or (prev.kind == "OP" and prev.text not in (")", "]", "}")) or (
                prev.kind == "ID" and prev.text in _JS_REGEX_PREV_KW
            ):
                end = self._regex_end(i)
                if end is not None:
                    self._advance_to(end)
                    self._emit("STR", i, end, line)
                    return
        ident_re = _IDENT_NODOLLAR_RE if self.lang == "go" else _IDENT_RE
        m = ident_re.match(s, i)
        if m:
            self.i = m.end()
            self._emit("ID", i, m.end(), line)
            return
        m = _NUM_RE.match(s, i)
        if m and m.end() > i:
            self.i = m.end()
            self._emit("NUM", i, m.end(), line)
            return
        self._op(line)

    def _op(self, line: int) -> None:
        s, i = self.s, self.i
        for op in _OPS:
            if s.startswith(op, i):
                self.i = i + len(op)
                self._emit("OP", i, self.i, line)
                return
        self.i = i + 1
        self._emit("OP", i, self.i, line)

    def _string(self, q: str, line: int) -> None:
        s, i = self.s, self.i
        j = i + 1
        multiline = self.lang == "php" or q == "`"
        raw = self.lang == "go" and q == "`"
        depth = 0
        while j < len(s):
            ch = s[j]
            if ch == "\\" and not raw:
                j += 2
                continue
            if ch == "\n" and not multiline:
                break
            if q == "`" and self.lang == "js":
                if s.startswith("${", j):
                    depth += 1
                    j += 2
                    continue
                if ch == "}" and depth:
                    depth -= 1
                elif ch == "`" and not depth:
                    j += 1
                    break
                j += 1
                continue
            if ch == q:
                j += 1
                break
            j += 1
        j = min(j, len(s))
        self._advance_to(j)
        self._emit("STR", i, j, line)

    def _regex_end(self, i: int) -> int | None:
        s = self.s
        j = i + 1
        in_class = False
        if j < len(s) and s[j] in "/*":
            return None
        while j < len(s):
            ch = s[j]
            if ch == "\n":
                return None
            if ch == "\\":
                j += 2
                continue
            if ch == "[":
                in_class = True
            elif ch == "]":
                in_class = False
            elif ch == "/" and not in_class:
                j += 1
                while j < len(s) and (s[j].isalnum() or s[j] == "_"):
                    j += 1
                return j
            j += 1
        return None


def _lex_python(text: str, line: int = 1) -> list[Tok]:
    out: list[Tok] = []
    try:
        for t in tokenize.generate_tokens(io.StringIO(text).readline):
            if t.type in (tokenize.NL, tokenize.ENCODING, tokenize.ENDMARKER):
                continue
            kind = {
                tokenize.NAME: "ID", tokenize.NUMBER: "NUM", tokenize.STRING: "STR",
                tokenize.OP: "OP", tokenize.COMMENT: "COMMENT", tokenize.NEWLINE: "NEWLINE",
                tokenize.INDENT: "INDENT", tokenize.DEDENT: "DEDENT",
            }.get(t.type, "OP")
            # Indentation width is irrelevant; only the block structure matters.
            txt = "" if kind in ("INDENT", "DEDENT", "NEWLINE") else t.string
            out.append(Tok(kind, txt, t.start[0] + line - 1))
    except (tokenize.TokenError, IndentationError, SyntaxError) as e:
        raise LexError(f"python tokenize failed: {e}") from e
    return out


def _lex_python_hunk(text: str, line: int, levels: list[int]) -> list[Tok]:
    """Tokenize a Python fragment that may start indented and dedent below its start.

    A scaffold of `if 1:` lines puts every indentation level of the hunk (both sides)
    on the tokenizer's stack. The scaffold is identical for old and new sides.
    """
    lv = sorted(set(levels) | {0})
    scaffold = "".join(" " * a + "if 1:\n" for a in lv[:-1])
    nscaf = scaffold.count("\n")
    return _lex_python(scaffold + text, line - nscaf)


_TWIG_COMMENT = re.compile(r"\{#.*?#\}", re.S)
_BLADE_COMMENT = re.compile(r"\{\{--.*?--\}\}", re.S)
_HTML_COMMENT = re.compile(r"<!--(?!\[if).*?-->", re.S)


def _lex_template(text: str, flavor: str, line: int = 1) -> list[Tok]:
    """Split a template into TEXT and COMMENT tokens. Everything else is output."""
    patterns = [_HTML_COMMENT]
    executable = {"twig": ("{{", "{%", "{#"), "blade": ("{{", "{!!", "@", "<?"), "html": ()}[flavor]
    if flavor == "twig":
        patterns.insert(0, _TWIG_COMMENT)
    elif flavor == "blade":
        patterns.insert(0, _BLADE_COMMENT)
    out: list[Tok] = []
    pos = 0
    cur_line = line
    while pos < len(text):
        best = None
        for p in patterns:
            m = p.search(text, pos)
            while m and p is _HTML_COMMENT and any(x in m.group(0)[4:-3] for x in executable):
                # Template code inside an HTML comment still executes: keep it as output.
                m = p.search(text, m.start() + 1)
            if m and (best is None or m.start() < best.start()):
                best = m
        end = len(text) if best is None else best.start()
        if end > pos:
            out.append(Tok("TEXT", text[pos:end], cur_line))
            cur_line += text.count("\n", pos, end)
        if best is None:
            break
        out.append(Tok("COMMENT", best.group(0), cur_line))
        cur_line += best.group(0).count("\n")
        pos = best.end()
    return out


# --- Log statements ----------------------------------------------------------

_LOG_LEVELS = {
    "debug", "info", "notice", "warning", "warn", "error", "critical", "alert",
    "emergency", "trace", "log", "exception",
}
_GO_LOG_FUNCS = {
    "Print", "Printf", "Println", "Debug", "Debugf", "Info", "Infof", "Warn", "Warnf",
    "Warning", "Warningf", "Error", "Errorf", "Trace", "Tracef", "DebugContext",
    "InfoContext", "WarnContext", "ErrorContext",
}
_LOGGER_NAMES = {"logger", "log", "logging", "_logger", "_log", "LOGGER", "LOG", "Log", "slog"}
_PURE_CALLS = {
    # PHP
    "sprintf", "json_encode", "count", "implode", "join", "get_class", "gettype", "strval", "intval", "floatval", "boolval", "is_null", "is_array", "trim",
    "strtolower", "strtoupper", "substr", "strlen", "array_keys", "array_values", "date",
    # Python
    "str", "repr", "len", "type", "int", "float", "bool", "format", "sorted", "list", "dict",
    "tuple", "id",
    # JS
    "String", "Number", "Boolean", "stringify", "toString", "toISOString", "keys", "values",
    "entries",
    # Go
    "Sprintf", "Sprint", "Sprintln", "Errorf", "Any", "String", "Int", "Int64", "Bool",
    "Duration", "Err", "Float64", "Time",
}
_GETTER_RE = re.compile(r"^(get|is|has|to)(?:[A-Z_].*)?$|^(get|is|has|to)$")
_ASSIGN_OPS = {
    "=", "+=", "-=", "*=", "/=", "%=", ".=", "**=", "??=", "<<=", ">>=", ">>>=", "&=", "|=",
    "^=", "&^=", "&&=", "||=", "++", "--", ":=", "<-",
}
_EFFECT_KW = {"await", "yield", "lambda", "function", "fn", "new", "go", "defer", "clone",
              "include", "require", "include_once", "require_once", "eval", "exit", "die"}


def _stmt_start_ok(lang: str, prev: Tok | None, cur: Tok) -> bool:
    if prev is None:
        return True
    if lang == "python":
        return prev.kind in ("NEWLINE", "INDENT", "DEDENT") or prev.text == ";"
    if lang == "php" and prev.kind == "OPEN":
        return True
    if prev.kind == "OP" and prev.text in (";", "{", "}"):
        return True
    if lang == "go" and cur.nl_before:
        return prev.kind in ("ID", "NUM", "STR") or prev.text in (")", "]", "}", ":")
    return False


def _match_paren(toks: list[Tok], i: int) -> int | None:
    """toks[i] is '('; return the index of its matching ')'."""
    depth = 0
    for j in range(i, len(toks)):
        t = toks[j]
        if t.kind == "OP" and t.text in ("(", "[", "{"):
            depth += 1
        elif t.kind == "OP" and t.text in (")", "]", "}"):
            depth -= 1
            if depth == 0:
                return j if t.text == ")" else None
        elif t.kind in ("OPEN", "CLOSE", "TEXT", "INDENT", "DEDENT"):
            return None
    return None


def _args_pure(lang: str, args: list[Tok]) -> bool:
    for k, t in enumerate(args):
        if t.kind == "OP" and t.text in _ASSIGN_OPS:
            # In Python, `=` inside call arguments is a keyword argument.
            if not (lang == "python" and t.text == "="):
                return False
        if t.kind == "ID" and t.text in _EFFECT_KW:
            return False
        if t.kind == "OP" and t.text == "(" and k > 0:
            callee = args[k - 1]
            if callee.kind == "ID":
                if callee.text not in _PURE_CALLS and not _GETTER_RE.match(callee.text.lstrip("$")):
                    return False
            elif callee.kind == "OP" and callee.text in (")", "]"):
                return False  # calling the result of a call or index
            # otherwise a grouping paren
        if t.kind == "STR" and _interpolates_call(lang, t.text):
            return False
    return True


def _interpolates_call(lang: str, s: str) -> bool:
    if lang == "python":
        m = re.match(r"^[rRbBuU]*[fF][rRbB]*", s)
        return bool(m) and "(" in s
    if lang == "js":
        return s.startswith("`") and "${" in s and "(" in s
    if lang == "php":
        return (s.startswith('"') or s.startswith("<<<")) and ("{$" in s or "${" in s) and "(" in s
    return False


def _log_head(lang: str, toks: list[Tok], i: int) -> int | None:
    """If a log call starts at toks[i], return the index of its '(' token."""

    def t(k: int) -> Tok | None:
        return toks[k] if 0 <= k < len(toks) else None

    def is_(k: int, *texts: str) -> bool:
        x = t(k)
        return x is not None and x.text in texts

    def ident(k: int) -> str | None:
        x = t(k)
        return x.text if x is not None and x.kind == "ID" else None

    j = i
    if lang == "php":
        # error_log(...)
        if ident(j) == "error_log" and is_(j + 1, "("):
            return j + 1
        # [\][Ns\]Log::level(...)  or  Log::channel('x')->level(...)
        k = j
        while is_(k, "\\") or (ident(k) and is_(k + 1, "\\")):
            k += 1
        if ident(k) == "Log" and is_(k + 1, "::"):
            k += 2
            if ident(k) == "channel" and is_(k + 1, "("):
                close = _match_paren(toks, k + 1)
                if close is None or not is_(close + 1, "->"):
                    return None
                k = close + 2
            if (ident(k) or "").lower() in _LOG_LEVELS and is_(k + 1, "("):
                return k + 1
            return None
        # app('log')->level(...)  /  logger()->level(...)
        if ident(j) in ("app", "logger") and is_(j + 1, "("):
            close = _match_paren(toks, j + 1)
            if close is None:
                return None
            inner = toks[j + 2:close]
            if ident(j) == "app" and not (len(inner) == 1 and inner[0].text in ("'log'", '"log"')):
                return None
            if ident(j) == "logger" and inner:
                return None
            k = close + 1
            if is_(k, "->") and (ident(k + 1) or "").lower() in _LOG_LEVELS and is_(k + 2, "("):
                return k + 2
            return None
        # $this->logger->level(...), $logger->level(...)
        k = j
        if ident(k) == "$this" and is_(k + 1, "->"):
            k += 2
            name = ident(k)
        else:
            name = ident(k)
        if name and name.lstrip("$") in _LOGGER_NAMES and is_(k + 1, "->"):
            if (ident(k + 2) or "").lower() in _LOG_LEVELS and is_(k + 3, "("):
                return k + 3
        return None
    if lang == "python":
        k = j
        if ident(k) in ("self", "cls") and is_(k + 1, "."):
            k += 2
        if ident(k) in _LOGGER_NAMES and is_(k + 1, "."):
            if ident(k + 2) in _LOG_LEVELS and is_(k + 3, "("):
                return k + 3
        return None
    if lang == "js":
        if ident(j) == "console" and is_(j + 1, ".") and ident(j + 2) in (
            "log", "debug", "info", "warn", "error", "trace"
        ) and is_(j + 3, "("):
            return j + 3
        k = j
        if ident(k) == "this" and is_(k + 1, "."):
            k += 2
        if ident(k) in _LOGGER_NAMES and is_(k + 1, "."):
            if ident(k + 2) in _LOG_LEVELS and is_(k + 3, "("):
                return k + 3
        return None
    if lang == "go":
        k = j
        # receiver chain like s.logger.Info(...)
        while ident(k) and is_(k + 1, ".") and ident(k + 2) and is_(k + 3, "."):
            k += 2
        name = ident(k)
        if name and is_(k + 1, ".") and ident(k + 2) in _GO_LOG_FUNCS and is_(k + 3, "("):
            if name in ("log", "slog") or name.lower().endswith("logger"):
                if name == "log" and toks[k + 2].text not in ("Print", "Printf", "Println"):
                    return None
                return k + 3
        return None
    return None


def strip_logs(lang: str, toks: list[Tok]) -> list[Tok]:
    """Remove whole log statements from a comment-free token stream."""
    out: list[Tok] = []
    i = 0
    n = len(toks)
    while i < n:
        if _stmt_start_ok(lang, out[-1] if out else None, toks[i]):
            paren = _log_head(lang, toks, i)
            if paren is not None:
                close = _match_paren(toks, paren)
                if close is not None and _args_pure(lang, toks[paren + 1:close]):
                    end = _stmt_end(lang, toks, close + 1)
                    if end is not None:
                        i = end
                        continue
        out.append(toks[i])
        i += 1
    return out


def _stmt_end(lang: str, toks: list[Tok], k: int) -> int | None:
    """Return the index after the log statement's terminator, or None if not a statement."""
    nxt = toks[k] if k < len(toks) else None
    if nxt is not None and nxt.kind == "OP" and nxt.text == ";":
        return k + 1
    if lang == "php":
        return k if nxt is not None and nxt.kind == "CLOSE" else None
    if lang == "python":
        if nxt is None:
            return k
        return k + 1 if nxt.kind == "NEWLINE" else None
    # js, go: automatic semicolon insertion
    if nxt is None or nxt.nl_before or (nxt.kind == "OP" and nxt.text == "}"):
        return k
    return None


# --- Per-file analysis -------------------------------------------------------

TEMPLATE_DIR_RE = re.compile(r"(^|/)(views?|templates?|tpl|layouts?|partials?|Templates?)(/|$)")
HTML_TAG_RE = re.compile(
    r"</?(html|head|body|div|span|a|p|ul|ol|li|table|thead|tbody|tr|td|th|form|input|button|"
    r"label|select|option|textarea|h[1-6]|img|br|hr|nav|section|header|footer|script|style|"
    r"link|meta|strong|em|i|b|small|iframe)\b",
    re.I,
)

LANG_BY_EXT = {
    ".php": "php", ".phtml": "php", ".tpl": "php",
    ".py": "python",
    ".js": "js", ".mjs": "js", ".cjs": "js", ".jsx": "js",
    ".ts": "js", ".mts": "js", ".cts": "js", ".tsx": "js",
    ".go": "go",
    ".twig": "twig",
    ".html": "html", ".htm": "html",
}


def language_of(path: str) -> str | None:
    low = path.lower()
    if low.endswith(".blade.php"):
        return "blade"
    return LANG_BY_EXT.get(Path(low).suffix)


@dataclass
class FileResult:
    path: str
    language: str | None
    behavior_changing: bool
    change: str  # whitespace | comment | log | code | template | file | unknown | none
    reasons: list[str]
    mode: str  # full | hunk | meta


@dataclass
class DiffAnalysis:
    behavior_changing: bool
    files: list[FileResult]

    def to_dict(self) -> dict:
        return {"behavior_changing": self.behavior_changing, "files": [asdict(f) for f in self.files]}

    @property
    def changed_paths(self) -> list[str]:
        return [f.path for f in self.files]


def _lex(lang: str, text: str, *, path: str, line: int = 1, hunk: bool = False,
         py_levels: list[int] | None = None, start: dict | None = None) -> list[Tok]:
    start = start or {}
    if lang == "python":
        if hunk:
            return _lex_python_hunk(text, line, py_levels or [])
        return _lex_python(text, line)
    if lang in ("twig", "blade", "html"):
        return _lex_template(text, lang, line)
    jsx = path.lower().endswith((".jsx", ".tsx"))
    return _CLexer(text, lang, line=line, php_html=start.get("php_html", False),
                   in_block_comment=start.get("in_comment", False), jsx=jsx).run()


def _starts_in_docblock(text: str) -> bool:
    """Hunk-local guess: does this fragment begin inside a /* ... */ comment?

    Only if every line up to and including the first `*/` is a `*`-prefixed docblock
    line. Anything else (including a long docblock with no `*/` in the hunk) is
    lexed as code, which can only err toward behavior-changing.
    """
    for ln in text.split("\n"):
        if not re.match(r"^\s*\*", ln) or "/*" in ln:
            return False
        if "*/" in ln:
            return True
    return False


def _php_starts_html(old: str, new: str, path: str) -> bool:
    for text in (old, new):
        m = re.search(r"<\?php|<\?=|\?>", text, re.I)
        if m:
            return m.group(0) != "?>"
    low = path.lower()
    if low.endswith((".tpl", ".phtml", ".tpl.php")) or TEMPLATE_DIR_RE.search(path):
        return True
    return bool(HTML_TAG_RE.search(old) or HTML_TAG_RE.search(new))


_TEXT_PIECE = re.compile(r"\s+|\S+")
_WS_SENSITIVE = re.compile(r"<pre\b|<textarea\b|<script\b|white-space", re.I)


def _normalize(lang: str, toks: list[Tok], level: int, collapse_ws: bool = False) -> list[Tok]:
    if level >= 1:
        toks = [t for t in toks if t.kind != "COMMENT"]
    # Comments removed from template text join the text around them.
    merged: list[Tok] = []
    for t in toks:
        if t.kind == "TEXT" and merged and merged[-1].kind == "TEXT":
            merged[-1] = Tok("TEXT", merged[-1].text + t.text, merged[-1].line)
        elif t.kind == "TEXT" and t.text == "":
            continue
        else:
            merged.append(t)
    # Split template text into words and whitespace runs so differences are
    # located precisely; collapse whitespace runs when HTML would.
    pieces: list[Tok] = []
    for t in merged:
        if t.kind != "TEXT":
            pieces.append(t)
            continue
        line = t.line
        for m in _TEXT_PIECE.finditer(t.text):
            x = m.group(0)
            pieces.append(Tok("TEXT", " " if collapse_ws and x.isspace() else x, line))
            line += x.count("\n")
    merged = pieces
    if level >= 2 and lang in ("php", "python", "js", "go"):
        merged = strip_logs(lang, merged)
    return merged


def _key(toks: list[Tok]) -> list[tuple[str, str]]:
    return [(t.kind, t.text) for t in toks]


def _show(t: Tok) -> str:
    return t.text if t.text else f"<{t.kind}>"


def _describe(a: list[Tok], b: list[Tok]) -> tuple[str, str]:
    """Return (change kind, human reason) for the first difference."""
    ka, kb = _key(a), _key(b)
    # Trim the common prefix and suffix: exact, linear, and unambiguous on repetitive
    # code (sequence alignment can pick a shifted copy and report the wrong line).
    i = 0
    while i < min(len(ka), len(kb)) and ka[i] == kb[i]:
        i += 1
    j = 0
    while j < min(len(ka), len(kb)) - i and ka[-1 - j] == kb[-1 - j]:
        j += 1
    if i < len(ka) or i < len(kb):
        ta, tb = a[i:len(a) - j], b[i:len(b) - j]
        # Keep the reason short: show at most a few tokens of each side.
        ta, tb = ta[:12], tb[:12]
        line = tb[0].line if tb else (ta[0].line if ta else (b[i - 1].line if i else 0))
        if all(t.kind == "TEXT" for t in ta + tb):
            old = "".join(t.text for t in ta)
            new = "".join(t.text for t in tb)
            # Narrow to the differing span inside the template text.
            p = 0
            while p < min(len(old), len(new)) and old[p] == new[p]:
                p += 1
            q = 0
            while q < min(len(old), len(new)) - p and old[-1 - q] == new[-1 - q]:
                q += 1
            line += new[:p].count("\n")
            lo = max(0, p - 20)
            old_s, new_s = old[lo:len(old) - q], new[lo:len(new) - q]
            return "template", f"template output changed near line {line}: {_short(old_s)!r} -> {_short(new_s)!r}"
        old = " ".join(_show(t) for t in ta)
        new = " ".join(_show(t) for t in tb)
        return "code", f"code changed near line {line}: {_short(old)!r} -> {_short(new)!r}"
    return "code", "token streams differ"


def _short(s: str, n: int = 80) -> str:
    return s if len(s) <= n else s[: n - 3] + "..."


_LEVEL_NAMES = {0: "whitespace", 1: "comment", 2: "log"}


def _compare(lang: str, old: list[Tok], new: list[Tok], collapse_ws: bool) -> tuple[bool, str, str]:
    """Return (behavior_changing, change kind, reason)."""
    for level in (0, 1, 2):
        a = _normalize(lang, old, level, collapse_ws)
        b = _normalize(lang, new, level, collapse_ws)
        if _key(a) == _key(b):
            name = _LEVEL_NAMES[level]
            return False, name, f"{name}-only change"
    kind, reason = _describe(a, b)
    return True, kind, reason


def _rank(kind: str) -> int:
    return {"none": -1, "whitespace": 0, "comment": 1, "log": 2}[kind]


def _analyze_file(fp: FilePatch, snapshot_root: Path | None) -> FileResult:
    path = fp.path
    lang = language_of(path)
    meta = []
    if fp.is_binary:
        meta.append("binary file changed")
    if fp.is_new:
        meta.append("new file")
    if fp.is_deleted:
        meta.append("file deleted")
    if fp.is_rename:
        meta.append(f"file renamed from {fp.old_path}")
    if fp.is_copy:
        meta.append(f"file copied from {fp.old_path}")
    if fp.mode_change:
        meta.append("file mode changed")
    if meta:
        return FileResult(path, lang, True, "file", meta, "meta")
    if not fp.hunks:
        return FileResult(path, lang, False, "none", ["no content change"], "meta")
    if lang is None:
        return FileResult(path, None, True, "unknown",
                          [f"unrecognized file type {Path(path).suffix or '(none)'}; assumed behavior-changing"],
                          "meta")

    # Full-file mode.
    if snapshot_root is not None and fp.old_path is not None:
        src = snapshot_root / fp.old_path
        if src.is_file():
            old_text = src.read_bytes().decode("utf-8", "surrogateescape")
            try:
                new_text = apply_hunks(old_text, fp.hunks)
            except DiffParseError as e:
                return FileResult(path, lang, True, "unknown",
                                  [f"diff does not apply to snapshot: {e}"], "full")
            # A PHP file starts in inline-HTML mode until its first open tag.
            start = {"php_html": lang == "php"}
            try:
                old = _lex(lang, old_text, path=path, start=start)
                new = _lex(lang, new_text, path=path, start=start)
            except LexError as e:
                return FileResult(path, lang, True, "unknown", [f"could not tokenize: {e}"], "full")
            collapse = not _WS_SENSITIVE.search(old_text + new_text)
            changed, kind, reason = _compare(lang, old, new, collapse)
            return FileResult(path, lang, changed, kind, [reason], "full")

    # Hunk-local mode.
    worst = "none"
    reasons: list[str] = []
    for h in fp.hunks:
        old_text = "\n".join(h.side("-")) + ("" if h.old_no_eol else "\n")
        new_text = "\n".join(h.side("+")) + ("" if h.new_no_eol else "\n")
        if not h.side("-"):
            old_text = ""
        if not h.side("+"):
            new_text = ""
        start: dict = {}
        if lang in ("php", "js", "go"):
            php_html = lang == "php" and _php_starts_html(old_text, new_text, path)
            start["php_html"] = php_html
            if not php_html:
                start["in_comment"] = _starts_in_docblock(old_text) and _starts_in_docblock(new_text)
        levels = []
        if lang == "python":
            for text in (old_text, new_text):
                for ln in text.split("\n"):
                    if ln.strip():
                        levels.append(len(ln) - len(ln.lstrip(" \t")))
        try:
            old = _lex(lang, old_text, path=path, line=h.old_start, hunk=True, py_levels=levels, start=start)
            new = _lex(lang, new_text, path=path, line=h.new_start, hunk=True, py_levels=levels, start=start)
        except LexError as e:
            return FileResult(path, lang, True, "unknown",
                              [f"hunk at line {h.old_start}: could not tokenize ({e}); "
                               "pass the snapshot for full-file analysis"], "hunk")
        changed, kind, reason = _compare(lang, old, new, collapse_ws=False)
        if changed:
            return FileResult(path, lang, True, kind, [f"hunk at line {h.old_start}: {reason}"], "hunk")
        reasons.append(f"hunk at line {h.old_start}: {reason}")
        if _rank(kind) > _rank(worst):
            worst = kind
    return FileResult(path, lang, False, worst, reasons, "hunk")


def analyze_diff(diff_text: str, snapshot_root: str | Path | None = None) -> DiffAnalysis:
    """Classify a unified diff against the snapshot. Never raises on bad input:
    anything unparseable is reported as behavior-changing."""
    root = Path(snapshot_root) if snapshot_root is not None else None
    if not diff_text.strip():
        return DiffAnalysis(False, [])
    try:
        patches = parse_unified_diff(diff_text)
    except DiffParseError as e:
        return DiffAnalysis(True, [FileResult("<diff>", None, True, "unknown",
                                              [f"diff could not be parsed: {e}"], "meta")])
    if not patches:
        return DiffAnalysis(True, [FileResult("<diff>", None, True, "unknown",
                                              ["non-empty diff with no file patches"], "meta")])
    files = [_analyze_file(fp, root) for fp in patches]
    return DiffAnalysis(any(f.behavior_changing for f in files), files)


def is_behavior_changing(diff_text: str, snapshot_root: str | Path | None = None) -> bool:
    return analyze_diff(diff_text, snapshot_root).behavior_changing


def changed_line_count(diff_text: str) -> int:
    """Added + removed lines (a crude diff size, used for fix-quality comparisons)."""
    try:
        patches = parse_unified_diff(diff_text)
    except DiffParseError:
        return sum(1 for ln in diff_text.splitlines()
                   if ln[:1] in "+-" and not ln.startswith(("+++", "---")))
    return sum(1 for p in patches for h in p.hunks for tag, _ in h.lines if tag in "+-")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("diff", help="unified diff file ('-' for stdin)")
    ap.add_argument("--snapshot", help="source tree the diff was taken against")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.diff == "-" else Path(args.diff).read_text(errors="surrogateescape")
    result = analyze_diff(text, args.snapshot)
    print(json.dumps(result.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
