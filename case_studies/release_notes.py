"""Release notes written from a practice run's source diff alone.

Exam agents are told about a practice run's software changes, never about the task. A practice agent's own notes
could carry a recipe for the exam (which labels to look for, click positions), so a fresh model that never saw the
task, the cases or the practice run reads only the code diff (documentation files removed) and writes user-facing
release notes. It can only describe what the software now does. The notes are an input to exam agents, never a
score. Prompts never mention bugs, so words such as "fix" or "bug" in the notes are replaced by neutral
ones before an exam (neutralize).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import anthropic

from harness.pricing import ANTHROPIC_PRICES
from run import budget

MODEL = "claude-opus-5-5"
MAX_DIFF_CHARS = 60_000
PROMPT = """Below is a source-code diff to {app}. Write short release notes for {app}'s users: what changed in the software and how to use it (menu items, hotkeys, dialogs, behaviour, defaults). Describe only what the code does. Do not guess why it was changed, what files or data it was used on, or what problems its users have. Plain text, at most 250 words.

<diff>
{diff}
</diff>"""


def code_only(diff: str) -> str:
    """The diff without documentation files (.md, .txt, .rst). Handles both `git diff` headers
    ("diff --git a/x b/x") and `diff -ruN` headers ("diff -ruN /base/x /episode/x"); the file is the header's
    last path."""
    parts = re.split(r"(?m)^(?=diff (?:--git|-\S+) )", diff)
    keep = [p for p in parts if p.strip()
            and not re.match(r"diff [^\n]*\.(md|txt|rst)[ \t]*(\n|$)", p)]
    return "".join(keep)


def write(app: str, diff: str, ledger: str) -> dict:
    code = code_only(diff)
    if not code.strip():
        return {"text": "", "model": MODEL, "diff_chars": 0}
    client = anthropic.Anthropic()
    msg = client.messages.create(model=MODEL, max_tokens=2000, messages=[
        {"role": "user", "content": PROMPT.format(app=app, diff=code[:MAX_DIFF_CHARS])}])
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    p = ANTHROPIC_PRICES[MODEL]
    usd = (msg.usage.input_tokens * p.input + msg.usage.output_tokens * p.output) / 1e6
    budget.charge(usd, f"{ledger} release notes from diff ({MODEL})")
    return {"text": text, "model": MODEL, "diff_chars": len(code), "truncated": len(code) > MAX_DIFF_CHARS,
            "usd": round(usd, 4)}


def cached(app: str, keep: Path, ledger: str) -> str:
    """Release notes for a practice build from its keep/src.diff, written once to keep/RELEASE_NOTES_FROM_DIFF.json."""
    f = keep / "RELEASE_NOTES_FROM_DIFF.json"
    if not f.exists():
        f.write_text(json.dumps(write(app, (keep / "src.diff").read_text(), ledger), indent=1, ensure_ascii=False))
    return json.loads(f.read_text())["text"]


# Words a release note may not use, and the neutral word each becomes.
NEUTRAL = {"fixed": "set", "fix": "change", "fixes": "changes", "fixing": "changing", "bug": "issue",
           "bugs": "issues", "buggy": "unreliable", "broken": "not working", "debug": "inspect",
           "debugging": "inspecting"}


def neutralize(text: str) -> tuple[str, list[str]]:
    from harness.prompts import _BANNED_RE
    hits = []

    def sub(m):
        w = m.group(0)
        rep = NEUTRAL.get(w.lower(), "change")
        hits.append(f"{w}->{rep}")
        return rep.capitalize() if w[0].isupper() else rep
    return _BANNED_RE.sub(sub, text), hits
