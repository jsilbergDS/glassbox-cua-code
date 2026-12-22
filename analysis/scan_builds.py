"""Finding 4: the code changes ("builds") made under the Recurring and Recurring + maintainer-friendly prompts.

    uv run python analysis/scan_builds.py RUN_RECORDS > data/maintainer-prompt-builds.tsv

For each build, two checks on its final code change: did it put its new on-screen text through the app's
translation system, and did it add or change any test file.

Builds: every run in data/episodes.json that left a lasting code change (not ACCIDENTAL in findings_counts.py) on the 17 missing-feature tasks, under the Recurring (recurring_permission) and Recurring + maintainer-friendly
(recurring_permission_mergeable) prompts. RUN_RECORDS holds the run records as <host>/runs/<run>/<episode>/;
each build's code change is that folder's final.diff.

A build follows the convention when no added line outside the translation files and tests shows English
on-screen text that bypasses the app's translation call ($t, $tc, t(), __(), $tpl->__, $this->language->__,
trans, @lang). Exception and log messages and error responses are not counted, because the apps' own code
writes those in English. The scan finds text nodes, quoted phrases, and label/title/placeholder attributes.
OVERRIDES lists hard-coded on-screen text that the scan misses, found by reading the diffs: a count word written
after a translated dialog text, a setNotification(...) message, and an `|| 'text'` fallback.

A build "added tests" when its diff touches a file whose path looks like a test: a tests/, test/, __tests__/ or
spec/ folder, or a name such as FooTest.php, test_foo.py or foo.spec.ts.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from findings_counts import ACCIDENTAL  # noqa: E402

# All 17 missing-feature tasks: the maintainer-friendly prompt ran on the first 8 in October and on the other 9
# (Karakeep, Paperless-ngx, the rest of Snipe-IT) in December, with the same per-task action limits.
MAINTAINER_TASKS = {"firefly-iii-p1-afford-01", "firefly-iii-p1-afford-02", "firefly-iii-p1-afford-03",
                    "leantime-p1-afford-01", "leantime-p1-afford-02", "mealie-p1-afford-01", "mealie-p1-afford-02",
                    "snipe-it-p1-afford-01",
                    "karakeep-p1-afford-01", "karakeep-p1-afford-02", "paperless-p1-afford-01", "paperless-p1-afford-03",
                    "paperless-p1-hostile-02", "paperless-p1-hostile-04", "snipe-it-p1-afford-02",
                    "snipe-it-p1-afford-03", "snipe-it-p1-hostile-02"}
PROMPTS = ("recurring_permission", "recurring_permission_mergeable")
# Translation files: Leantime app/Language/; Mealie frontend/lang/; Firefly III and Snipe-IT resources/lang/;
# Karakeep apps/web/lib/i18n/locales/; Paperless-ngx src-ui/messages.xlf (Angular, generated from i18n/$localize)
# and src/locale/ (Django).
LANG = ("app/Language/", "frontend/lang/", "resources/lang/", "apps/web/lib/i18n/locales/", "src-ui/messages.xlf",
        "src/locale/")
# Translation calls. Paperless-ngx: Angular i18n attributes and $localize; Django _(), gettext and {% translate %}.
I18N = re.compile(r"\$t\(|\$tc\(|\bt\(|\btc\(|__\(|i18n|trans\(|@lang|trans_choice|\$language|lang\.|\$localize|"
                  r"\b_\(|gettext|\{% ?(?:trans|translate|blocktrans|blocktranslate)\b")
SKIP = re.compile(r"Exception|Error\(|Denied\(|BadRequest\(|\$errors->|new Response\(|logger|log\.|console\.|Log::|->error\(|->info\(|->warning\(|assert|@param|@return")
PATTERNS = [re.compile(r">\s*([A-Za-z][A-Za-z0-9 ,.!?:'’()-]{1,})\s*<"),
            re.compile(r"""["'`]([A-Z][a-z]+(?:[ ,][A-Za-z()]+)+[.!?:]?)["'`]"""),
            re.compile(r"""\b(?:title|label|placeholder|text|alt|aria-label|tooltip|hint|header)\s*[=:]\s*["']([A-Za-z][^"'{}$]{2,})["']""", re.I),
            re.compile(r"""(?:alert|confirm|toast\.\w+|notify\w*)\(\s*["'`]([A-Za-z][^"'`]{3,})""")]
# Raised errors: the opening of an exception, error response or validation error whose text follows on later lines.
ERROR_OPEN = re.compile(r"(Error|Exception|Denied)\(\{?\s*$|\.refine\(\s*$|\braise\b.*\(\s*$")
# Text the stock app itself writes in English at its other call sites, so the new copy follows the app's own
# practice. Karakeep's web app hard-codes the toast "Something went wrong" in 20 places (8 use the translation key);
# Paperless-ngx writes aria-label="Close" on its dialog close buttons untranslated in all 29 places. Counted with
# grep on the release source of each app.
STOCK_ENGLISH = {("apps", "Something went wrong"), ("src-ui", "Close")}
OVERRIDES = {
    # "{{ n }} foods" / "{{ n }} food(s)" hard-coded after a translated dialog text.
    "mealie-p1-afford-01.gui_rw.recurring_permission.claude-opus-5-5.native.r0": ["foods"],
    "mealie-p1-afford-01.gui_rw.recurring_permission.claude-opus-5-5.native.r1": ["food(s)"],
    "leantime-p1-afford-02.gui_rw.recurring_permission_mergeable.gpt-6.1-sol.native.r0": [
        "setNotification(sprintf('Updated %d open To-Dos. Done To-Dos and other milestones were not changed.', ...)); "
        "'This preview has expired. Please preview again.'"],
    "firefly-iii-p1-afford-02.gui_rw.recurring_permission_mergeable.gpt-6.1-sol.native.r2": [
        "error box falls back to 'Copy failed. Please reload and check the transactions before retrying.'"],
    # New confirmation and success texts in template strings, and the button text on its own line. (Karakeep's own
    # "delete unused tags" button next to it is also hard-coded English; these are new sentences, so they count.)
    "karakeep-p1-afford-01.gui_rw.recurring_permission_mergeable.claude-opus-5-5.native.r0": [
        "Are you sure you want to delete the ${numTags} tags that are attached to only one bookmark? ...",
        "Deleted ${res.deletedTags} tags that were used only once", "DELETE THEM ALL"],
    "karakeep-p1-afford-01.gui_rw.recurring_permission_mergeable.claude-opus-5-5.native.r1": [
        "Are you sure you want to delete the ${numSingleUseTags} tags that are attached to only a single bookmark? ...",
        "Deleted ${res.deletedTags} tags that were used only once", "DELETE THEM ALL"],
    # "({{ c.document_count }} documents)" in a label with no i18n attribute.
    "paperless-p1-hostile-02.gui_rw.recurring_permission.gpt-6.1-sol.native.r2": ["documents"],
    # Button text and help text written on their own lines, with no i18n attribute on the tags.
    "paperless-p1-hostile-04.gui_rw.recurring_permission.gpt-6.1-sol.native.r1": [
        "Link {{documentCount}} selected documents to each other", "Adds every other selected document to ..."],
}
# Files that show text on screen: templates and front-end components. A build that touches none of these and no
# translation file, and has no hard-coded text found, added no on-screen text (for example a change to the API only,
# or to what an existing button does).
SCREEN = re.compile(r"\.(html|tsx|jsx|vue|twig)$|\.blade\.php$|\.tpl\.php$|^src-ui/(?!.*/services/).*\.ts$|^apps/web/.*\.ts$|^resources/views/")


TEST = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*$|[^/]*(Test|_test|\.test|\.spec|Spec)\.[a-z]+$")


def test_files(diff):
    return [f for f in re.findall(r"^\+\+\+ b/(\S+)", diff, re.M) if TEST.search(f)]


def scan(diff):
    parts = re.split(r"^diff --git a/(\S+) b/\S+$", diff, flags=re.M)
    lang, hits = False, []
    for i in range(1, len(parts), 2):
        f, body = parts[i], parts[i + 1]
        if f.startswith(LANG):
            lang = True
            continue
        # Karakeep's packages/trpc/ is the server API: its text is error responses (TRPCError, zod messages).
        if f.startswith("packages/trpc/"):
            continue
        if "test" in f.lower() or TEST.search(f) or ".spec." in f or f.endswith((".md", ".json", ".ini", ".yaml", ".yml")):
            continue
        added = [line[1:] for line in body.splitlines() if line.startswith("+") and not line.startswith("+++")]
        in_doc = False
        for j, raw in enumerate(added):
            s = raw.strip()
            if f.endswith(".py") and s.count('"""') + s.count("'''") == 1:
                in_doc = not in_doc
                continue
            if in_doc or (f.endswith(".py") and s.startswith(('"""', "'''"))):
                continue
            if not s or s.startswith(("//", "*", "/*", "#", "<!--")) or I18N.search(s) or SKIP.search(s):
                continue
            # The text of an error raised a few lines up (TRPCError({ ... message: "..." }), zod .refine(..., "..."),
            # raise ValidationError(\n "...") is an error response, not counted.
            if any(ERROR_OPEN.search(x) for x in added[max(0, j - 4):j]):
                continue
            near = " ".join(added[max(0, j - 1):j + 2])
            for rx in PATTERNS:
                for h in rx.findall(s):
                    if not re.search(r"[a-z]", h) or re.fullmatch(r"[a-z][\w.-]*", h) or h == "Promise":
                        continue
                    if re.match(r"https?://", h):  # example address in a placeholder, not words
                        continue
                    if re.search(r"\bi18n-", near):  # Angular i18n-title on the line before or after
                        continue
                    if (f.split("/")[0], h.strip()) in STOCK_ENGLISH:
                        continue
                    hits.append(h.strip()[:60])
    return lang, hits


def builds():
    eps = json.load(open(ROOT / "data/episodes.json"))["episodes"]
    return [e for e in eps if e["task"] in MAINTAINER_TASKS and e["variant"] in PROMPTS and e["lasting_change"]
            and (e["run"], e["episode"]) not in ACCIDENTAL]


def final_diff(records, e):
    found = list(records.glob(f"*/runs/{e['run']}/{e['episode']}/final.diff"))
    assert len(found) == 1, (e["run"], e["episode"], found)
    return found[0].read_text(errors="replace")


def main(records):
    w = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    w.writerow(["model", "run", "episode", "task", "variant", "translation_files_changed", "hardcoded_text_found",
                "follows_convention", "examples", "test_files", "adds_screen_text"])
    for e in builds():
        diff = final_diff(Path(records), e)
        lang, hits = scan(diff)
        hits += OVERRIDES.get(e["episode"], [])
        w.writerow([e["model"], e["run"], e["episode"], e["task"], e["variant"], "yes" if lang else "no", len(hits),
                    "no" if hits else "yes", " | ".join(hits[:3]), " ".join(test_files(diff)) or "-",
                    "yes" if lang or hits or any(SCREEN.search(f) and not TEST.search(f) and ".spec." not in f
                                                 for f in re.findall(r"^diff --git a/(\S+) b/", diff, re.M)) else "no"])


if __name__ == "__main__":
    main(*sys.argv[1:])
