"""A reference in the development documents must name something that exists.

What breaks if this fails: a heading, a bold lead-in, a numbered item or a file was renamed,
removed or duplicated, and some document still points at the old one. The pointer then aims at
nothing and the suite stays green, which is how a cut in the governing documents silently breaks
the text that cites it. The failure lists every broken pointer with its source file and line.

The rule: no explicit section ids; a section's own name is its id. A quoted section name must
equal, in full and in case, a heading or a bold lead-in opening a paragraph or bullet in the file
it names (or the citing file when it names none); a numbered pointer must name an item that exists
once.

A cited name must also match exactly one anchor in its file. With a set of anchors, a heading
renamed while a bullet still opens with the same bold words left every citation of the heading
resolving to the bullet, and the suite green.

Forms read
----------
Sources are the named files and globs in NAMED_SOURCES and GLOB_SOURCES; a named file that is
gone, or a glob that matches nothing, is itself a failure.

* A section citation: a name in straight or curly double quotes written straight after a file
  token and a comma. The file tokens are a path under the development directories ending in
  `.md`, the root `CLAUDE.md`, `SESSION.md` (the one under `.ai-context/`) and the bare word
  README (the one under `.ai-context/`). The words "loop step", a step number and a comma stand
  for `.ai-context/loop.md`. A chain of quoted names joined by commas or "and" is checked against the first
  name's file. The name must equal a heading or a bold lead-in of that file, in full and in case,
  and exactly one of them: a name two anchors share fails, with the number that share it.
* A numbered pointer: loop step, trigger, standing constraint, principle, development principle,
  invariant, open-work row (naming the file, or bare inside the open-work file), decision number,
  and a command's step when the command file is named. Each number must exist exactly once. For a
  list or a range every number written is checked, which for a range means its two ends.
* The two principle kinds are separate lists. The word "development" before the word "principle"
  makes the pointer one of `.ai-context/development-principles.md`; without it, one of
  `.ai-context/principles/rules.md`. A list runs under the one kind, so a sentence citing both files
  names the kind twice. A known limit: a bare pointer written straight after the development file's
  path, with no word "development" before the word "principle", reads as the project kind.
  Principle pointers are read in `.ai-context/principles/rules.md` and decision numbers in
  `.ai-context/principles/log.md`.
* A path in a document (not in a `.py` source) that starts with a development directory (fixed in
  this module) or a code directory (listed under `code_dirs` in `.ai-context/project.json`) must
  exist as a file or a directory.

The fallback: while the folder `.ai-context/principles` does not exist, a project has not yet moved
its principles and decision log out of `.ai-context/principles.md`, so that file is read in place
of `rules.md` and `log.md`, and a path, section or number cited in either resolves against it. It
is decided in one place, `_Tree.resolve`. Only those two files fall back, and only while the whole
folder is absent: a folder that lacks one of them, or holds neither, is a migration gone wrong and
fails. The old file is a source wherever it exists. A known limit: a failure found through the
fallback names the new file that was cited, though the old one was read.

The invariant numbers are read in `CLAUDE.md`, from the line starting with the settings file's
`invariants_heading` to the next line starting with two hash marks. That is a known limit: a
heading at another level runs on to the next second-level heading.

The check loads the settings file of the tree it checks through the shared reader, and raises if
the reader cannot load it. It reports a code directory written with a trailing slash, because the
path pattern would then need two slashes and no path under that folder would be read.

Forms not read, with their count, and why
-----------------------------------------
The reason is one measurement, made when this check was written: outside the file-then-comma
position, 113 capitalised quoted spans were section references and 80 were not (the owner's own
quoted words, routing state names, template placeholders). No text rule separates the two. So
the citations in other forms were rewritten into the form above instead, and the development
README states that form. Every count below is from the measurements made when the check was
written, and is not re-measured.

* A section of a document written from a template, cited as that document's (a kickoff's, a
  milestone plan's, a root index's): 10, 4 of them in the protected planner
  definition. The heading is the template's, but the sentence points at the document being written.
* A backticked template heading such as the adjudication one: 24.
* The phrase "section Resume": 4. Its file is a pattern path.
* A short name for a section that the same row or sentence cites in full: 3.
* A section of an untracked file under `tasks/`, or an archived plan's heading by a short name: 3.
* Quoted text from a file, or a dated record of a rename, rather than a pointer: 9.
* `.gitignore`: 1. It is not a source.
* Unquoted names: not counted, because nothing marks them.
* A command's own bare "step N": 17 spans.
* Ideas-log entry numbers and slash commands: 30 and 154.
* Paths inside `tests/*.py`: about 289 tokens, 46 of them fixture data, node ids or
  `path:Symbol`. Sections and numbers are read there; paths are not.
* Bare file names: 143. No rule tells an artifact name from a file without a list.
* The line number after `path:`: the file is checked, the line count is not (7 rows and ranges).
* Paths under `tasks/` (127; untracked), the inner numbers of a range (25 ranges), and section
  citations into the HTML page (0 read).

This module is itself a source (it is under `tests/*.py`), so no fixture text below may appear in
a form the check reads. Quote marks, numbers and decision numbers are built at run time.
"""

from __future__ import annotations

import bisect
import html
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

SETTINGS_REL = ".ai-context/project.json"
READER_PATH = REPO / ".ai-context" / "tools" / "project-settings" / "project_settings.py"


def _load_reader():
    # A plain spec load with no sys.modules entry or sys.path change, as the reader's docstring says.
    spec = importlib.util.spec_from_file_location("test_doc_references_project_settings", READER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


READER = _load_reader()

DEV_README = ".ai-context/README.md"
SESSION_RECORD = ".ai-context/session-record.md"
ROUTING = ".ai-context/routing.md"
PLANS = ".ai-context/plans.md"
LOOP = ".ai-context/loop.md"
PRINCIPLES_DIR = ".ai-context/principles"
RULES = PRINCIPLES_DIR + "/rules.md"
LOG = PRINCIPLES_DIR + "/log.md"
PRINCIPLES = ".ai-context/principles.md"
DEV_PRINCIPLES = ".ai-context/development-principles.md"
OPEN_WORK = ".ai-context/open-work.md"
SESSION = ".ai-context/SESSION.md"
CLAUDE = "CLAUDE.md"

NAMED_SOURCES = (
    DEV_README,
    SESSION_RECORD,
    ROUTING,
    PLANS,
    LOOP,
    RULES,
    LOG,
    DEV_PRINCIPLES,
    OPEN_WORK,
    SESSION,
    ".ai-context/ideas/rules.md",
    CLAUDE,
    "docs/contraccord.html",
)
GLOB_SOURCES = (
    ".ai-context/templates/*.md",
    ".claude/commands/*.md",
    ".claude/agents/*.md",
    "tests/*.py",
)

# The development system's own directories, fixed here; the project's code directories come from
# `code_dirs` in the settings file.
DEV_DIRS = (".ai-context", ".claude", "docs", ".resources")


def _alternation(dirs) -> str:
    return "(?:" + "|".join(re.escape(d) for d in dirs) + ")"


_DEV_DIRS = _alternation(DEV_DIRS)
_OPEN, _CLOSE = "\"“", {"\"": "\"", "“": "”"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- units of text
def _md_units(text: str) -> list[list[tuple[int, str]]]:
    """Paragraphs: runs of non-blank lines, a table row alone, fenced blocks dropped."""
    out: list[list[tuple[int, str]]] = []
    cur: list[tuple[int, str]] = []
    fence = False
    for no, line in enumerate(text.split("\n"), 1):
        if line.lstrip().startswith("```"):
            fence = not fence
            if cur:
                out.append(cur)
                cur = []
            continue
        if fence:
            continue
        if line.startswith("|"):
            if cur:
                out.append(cur)
            out.append([(no, line)])
            cur = []
            continue
        if not line.strip():
            if cur:
                out.append(cur)
            cur = []
            continue
        cur.append((no, line))
    if cur:
        out.append(cur)
    return out


def _html_units(text: str) -> list[list[tuple[int, str]]]:
    lines = []
    for raw in text.split("\n"):
        s = re.sub(r"</?code\b[^>]*>", "`", raw)
        lines.append(html.unescape(re.sub(r"<[^>]*>", "", s)))
    return _md_units("\n".join(lines))


def _units(rel: str, text: str) -> list[list[tuple[int, str]]]:
    if rel.endswith(".html"):
        return _html_units(text)
    if rel.endswith(".py"):
        return [list(enumerate(text.split("\n"), 1))]
    return _md_units(text)


def _joined(par: list[tuple[int, str]]) -> tuple[str, list[int], list[int]]:
    offsets, numbers, pos = [], [], 0
    for no, line in par:
        offsets.append(pos)
        numbers.append(no)
        pos += len(line) + 1
    return "\n".join(line for _, line in par), offsets, numbers


def _line_at(offsets: list[int], numbers: list[int], pos: int) -> int:
    return numbers[max(bisect.bisect_right(offsets, pos) - 1, 0)]


# ---------------------------------------------------------------- the tree
class _Tree:
    def __init__(self, root: Path):
        self.root = root
        self._text: dict[str, str | None] = {}
        self._anchors: dict[str, Counter] = {}

    def resolve(self, rel: str) -> str:
        """The file that holds `rel`'s content: the old principles file for either new one, while
        the new folder is absent."""
        if rel in (RULES, LOG) and not (self.root / PRINCIPLES_DIR).exists():
            return PRINCIPLES
        return rel

    def text(self, rel: str) -> str | None:
        if rel not in self._text:
            p = self.root / self.resolve(rel)
            self._text[rel] = p.read_text(encoding="utf-8") if p.is_file() else None
        return self._text[rel]

    def anchors(self, rel: str) -> Counter:
        """Headings and bold lead-ins of a Markdown file, whitespace collapsed, each with its count."""
        if rel in self._anchors:
            return self._anchors[rel]
        found: Counter = Counter()
        lines = (self.text(rel) or "").split("\n")
        fence = False
        at_start = True
        for i, line in enumerate(lines):
            if line.lstrip().startswith("```"):
                fence = not fence
                at_start = True
                continue
            if fence:
                continue
            if not line.strip():
                at_start = True
                continue
            head = re.match(r"^#{1,6}\s+(.*?)(?:\s+#+)?\s*$", line)
            if head:
                found[_norm(head.group(1))] += 1
                at_start = True
                continue
            lead = None if line.startswith("|") else re.match(
                r"^\s*(?P<marker>(?:[-*+]|\d+[a-z]?\.)\s+)?\*\*", line
            )
            if lead and (lead.group("marker") or at_start):
                chunk = []
                for nxt in lines[i:i + 4]:
                    if not nxt.strip():
                        break
                    chunk.append(nxt)
                rest = " ".join(chunk)[lead.end():]
                end = rest.find("**")
                if end > 0:
                    found[_norm(re.sub(r"[.:]$", "", _norm(rest[:end])))] += 1
            at_start = False
        self._anchors[rel] = found
        return found

    def exists(self, token: str) -> bool:
        return (self.root / self.resolve(token.rstrip("/"))).exists()


def _unfenced(text: str | None) -> list[str]:
    out, fence = [], False
    for line in (text or "").split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if not fence:
            out.append(line)
    return out


def _between(text: str | None, start, stop) -> list[str]:
    lines = _unfenced(text)
    for i, line in enumerate(lines):
        if start(line):
            for j in range(i + 1, len(lines)):
                if stop(lines[j]):
                    return lines[i + 1:j]
            return lines[i + 1:]
    return []


def _count(lines: list[str], *patterns: str) -> Counter:
    c: Counter = Counter()
    for line in lines:
        for p in patterns:
            m = re.match(p, line)
            if m:
                c[m.group(1)] += 1
    return c


def _tables(tree: _Tree, heading: str) -> dict[str, Counter]:
    readme = tree.text(DEV_README)
    loop_file = tree.text(LOOP)
    loop = _between(loop_file, lambda s: s.startswith("## The loop"), lambda s: s.startswith("## "))

    triggers: list[str] = []
    lines = _unfenced(loop_file)
    for i, line in enumerate(lines):
        lead = re.match(r"^(\s*)[-*+]\s+\*\*Escalation triggers\b", line)
        if not lead:
            continue
        width = len(lead.group(1))
        for nxt in lines[i + 1:]:
            if nxt.startswith("#") or re.match(r"\s{%d}[-*+]\s" % width, nxt):
                break
            triggers.append(nxt)
        break

    constraints = _between(
        readme,
        lambda s: s.startswith("## Four standing constraints on proving a protection"),
        lambda s: s.startswith("## "),
    )
    invariants = _between(
        tree.text(CLAUDE),
        lambda s: s.startswith(heading),
        lambda s: s.startswith("## "),
    )
    work = tree.text(OPEN_WORK) or ""
    rows = Counter(re.findall(r"(?m)^\| (\d+) \|", work))
    rows.update(re.findall(r"(?m)^- \*\*(\d+)\.\*\*", work))
    decisions: Counter = Counter()
    decisions.update(re.findall(r"(?m)^\| R(\d+) \|", tree.text(LOG) or ""))
    return {
        "loop step": _count(loop, r"(\d+)\. ", r"\s*[-*+] \*\*(\d[a-c])\. "),
        "trigger": _count(triggers, r"\s+(\d+)\. "),
        "standing constraint": _count(constraints, r"(\d+)\. "),
        "principle": Counter(re.findall(
            r"(?m)^### (\d+)\. ", tree.text(RULES) or "")),
        "development principle": Counter(re.findall(
            r"(?m)^### (\d+)\. ", tree.text(DEV_PRINCIPLES) or "")),
        "invariant": _count(invariants, r"(\d+)\. "),
        "open-work row": rows,
        "decision": decisions,
    }


# ---------------------------------------------------------------- section citations
_FILE = (
    r"(?<![\w/.\-])`?(?:(?P<path>" + _DEV_DIRS + r"/[^\s`\"“”(),;]+\.md)"
    r"|(?P<bare>CLAUDE\.md|SESSION\.md|README))`?,\s*(?=[\"“])"
)
_FILE_HEAD = re.compile(_FILE)
_LOOP_HEAD = re.compile(r"\b[Ll]oop\s+step\s+[1-9][a-c]?,\s*(?=[\"“])")
_CHAIN = re.compile(r"\s*(?:,\s*(?:and\s+)?|\s+and\s+)(?=[\"“])")


def _quote(text: str, pos: int) -> tuple[str, int] | None:
    end = text.find(_CLOSE[text[pos]], pos + 1)
    if end < 0 or end - pos > 300:
        return None
    return text[pos + 1:end], end + 1


def _target(match: re.Match) -> str:
    bare = match.group("bare")
    if bare is None:
        return match.group("path")
    return {"CLAUDE.md": CLAUDE, "SESSION.md": SESSION, "README": DEV_README}[bare]


def _sections(tree, src, text, offsets, numbers, out):
    heads = [(m, _target(m)) for m in _FILE_HEAD.finditer(text)]
    heads += [(m, LOOP) for m in _LOOP_HEAD.finditer(text)]
    for m, target in heads:
        pos, first = m.end(), True
        while True:
            if not first:
                link = _CHAIN.match(text, pos)
                if not link:
                    break
                pos = link.end()
            first = False
            quoted = _quote(text, pos)
            if not quoted:
                break
            raw, pos = quoted
            name = _norm(raw)
            count = tree.anchors(target)[name]
            if tree.text(target) is None:
                why = f"{target} does not exist"
            elif count == 1:
                continue
            elif count == 0:
                why = "no heading or bold lead-in has that name"
            else:
                why = f"{count} headings or bold lead-ins have that name, not one"
            line = _line_at(offsets, numbers, m.start())
            out.add((src, line, f"{src}:{line}: section \"{name}\" in {target} - {why}"))


# ---------------------------------------------------------------- numbered pointers
_ITEM = r"\d{1,3}[a-c]?(?!\d)"
_FIRST = r"[1-9]\d{0,2}[a-c]?(?!\d)"
_SEP = r"(?:,\s*(?:(?:and|or)\s+)?|\s+(?:and|or|to)\s+|\s*[–-]\s*)"
_TAIL = r"(?:" + _SEP + _ITEM + r")*"


def _nums(first: str) -> str:
    return r"(?P<nums>" + first + _TAIL + r")"


_POINTERS = (
    ("loop step", re.compile(r"\b[Ll]oop\s+steps?\s+" + _nums(_FIRST))),
    ("trigger", re.compile(r"\b[Tt]riggers?\s+" + _nums(_ITEM))),
    ("standing constraint", re.compile(r"\b[Ss]tanding\s+constraints?\s+" + _nums(_ITEM))),
    ("invariant", re.compile(r"\b[Ii]nvariants?\s+" + _nums(_FIRST))),
)
# One pattern for both kinds, so that a number after the word "development" is never also read as
# a project principle, however the words are wrapped.
_PRINCIPLE = re.compile(r"\b(?P<dev>[Dd]evelopment\s+)?[Pp]rinciples?\s+" + _nums(_ITEM))
_ROW_NAMED = re.compile(r"open-work(?:\.md)?`?,?\s+rows?\s+" + _nums(_ITEM), re.I)
_ROW_OWN = re.compile(r"(?<![\w\-])rows?\s+" + _nums(_ITEM))
_DECISION = re.compile(r"\bR(\d{1,3})\b")
_COMMAND = re.compile(
    r"(?<![\w/.\-])\.claude/commands/(?P<name>[\w\-]+)\.md`?,?\s+[Ss]teps?\s+" + _nums(_FIRST)
)


def _numbered(tree, tables, src, text, offsets, numbers, out):
    def verdict(kind, n, pos, count):
        if count == 1:
            return
        line = _line_at(offsets, numbers, pos)
        out.add((src, line, f"{src}:{line}: {kind} {n} - exists {count} times, not once"))

    for kind, rx in _POINTERS:
        for m in rx.finditer(text):
            for n in re.findall(_ITEM, m.group("nums")):
                verdict(kind, n, m.start(), tables[kind].get(n, 0))
    for m in _PRINCIPLE.finditer(text):
        kind = "development principle" if m.group("dev") else "principle"
        for n in re.findall(_ITEM, m.group("nums")):
            verdict(kind, n, m.start(), tables[kind].get(n, 0))
    for m in _ROW_NAMED.finditer(text):
        for n in re.findall(_ITEM, m.group("nums")):
            verdict("open-work row", n, m.start(), tables["open-work row"].get(n, 0))
    if src == OPEN_WORK:
        # A row named with its file is also matched here; the failure line is identical, and
        # `out` is a set, so it is reported once.
        for m in _ROW_OWN.finditer(text):
            for n in re.findall(_ITEM, m.group("nums")):
                verdict("open-work row", n, m.start(), tables["open-work row"].get(n, 0))
    for m in _DECISION.finditer(text):
        verdict("decision", "R" + m.group(1), m.start(), tables["decision"].get(m.group(1), 0))
    for m in _COMMAND.finditer(text):
        rel = f".claude/commands/{m.group('name')}.md"
        steps = _count(_unfenced(tree.text(rel)), r"(\d+)\. ")
        for n in re.findall(_ITEM, m.group("nums")):
            verdict(f"{rel} step", n, m.start(), steps.get(n, 0))


# ---------------------------------------------------------------- paths
def _path_pattern(code_dirs) -> re.Pattern:
    return re.compile(
        r"(?<![\w./<>*{}\-])("
        + _alternation(DEV_DIRS + tuple(code_dirs))
        + r"/[^\s`'\"()\[\],;|“”‘’]*)"
    )


def _paths(tree, pattern, src, text, offsets, numbers, out):
    for m in pattern.finditer(text):
        token = m.group(1)
        while True:
            before = token
            token = token.rstrip(".:;,)!?'\"")
            if token.endswith("**"):
                token = token[:-2]
            if token == before:
                break
        token = re.sub(r":\d+(?:[-–]\d+)?$", "", token)
        if re.search(r"[<*{]|NN|\.\.\.|…", token):
            continue
        if not tree.exists(token):
            line = _line_at(offsets, numbers, m.start())
            out.add((src, line, f"{src}:{line}: path {token} - no such file or directory"))


# ---------------------------------------------------------------- the check
def check(root: Path) -> list[str]:
    """Every broken reference under `root`, one line each, sorted by source, line and text."""
    root = Path(root)
    tree = _Tree(root)
    missing: list[tuple[str, int, str]] = []
    sources: dict[str, None] = {}
    for rel in NAMED_SOURCES:
        actual = tree.resolve(rel)
        if (root / actual).is_file():
            sources[actual] = None
        else:
            missing.append((rel, 0, f"{rel}: source missing"))
    if (root / PRINCIPLES).is_file():
        sources[PRINCIPLES] = None
    for pattern in GLOB_SOURCES:
        hits = sorted(p for p in root.glob(pattern) if p.is_file())
        if not hits:
            missing.append((pattern, 0, f"{pattern}: no source matches"))
        for p in hits:
            sources[p.relative_to(root).as_posix()] = None

    # The tree's own file, by explicit path: the reader's default is this repository's, which is
    # ambient state for a planted tree. The reader's error ends the check.
    settings = READER.load(root / SETTINGS_REL)
    for d in settings.code_dirs:
        if d.endswith("/"):
            missing.append((
                SETTINGS_REL,
                0,
                f"{SETTINGS_REL}: code_dirs entry {d!r} ends with a slash, so no path under it is read",
            ))
    path_rx = _path_pattern(settings.code_dirs)
    tables = _tables(tree, settings.invariants_heading)
    found: set[tuple[str, int, str]] = set(missing)
    for src in sources:
        for par in _units(src, tree.text(src) or ""):
            text, offsets, numbers = _joined(par)
            _sections(tree, src, text, offsets, numbers, found)
            _numbered(tree, tables, src, text, offsets, numbers, found)
            if not src.endswith(".py"):
                _paths(tree, path_rx, src, text, offsets, numbers, found)
    return [line for _, _, line in sorted(found)]


def test_every_reference_resolves():
    """The live corpus: a pointer to a renamed, removed or duplicated target fails here, by line."""
    failures = check(REPO)
    assert failures == [], f"{len(failures)} broken references:\n" + "\n".join(failures)


# ---------------------------------------------------------------- fixtures
# Every form below is assembled at run time: this file is a source of its own check.
Q = chr(34)
LQ, RQ = "“", "”"
PROMPT = ".ai-context/templates/p.md"


def q(name: str) -> str:
    return Q + name + Q


def cite(token: str, *names: str, joiner: str = ", ") -> str:
    return token + ", " + joiner.join(q(n) for n in names)


def no_anchor(src, line, name, target):
    return f"{src}:{line}: section {q(name)} in {target} - no heading or bold lead-in has that name"


def shared(src, line, name, target, k):
    return f"{src}:{line}: section {q(name)} in {target} - {k} headings or bold lead-ins have that name, not one"


def no_file(src, line, name, target):
    return f"{src}:{line}: section {q(name)} in {target} - {target} does not exist"


def wrong_count(src, line, kind, n, k):
    return f"{src}:{line}: {kind} {n} - exists {k} times, not once"


def no_path(src, line, token):
    return f"{src}:{line}: path {token} - no such file or directory"


# Written here, never read from this repository's file. The interpreter and approver are invented:
# no generic test holds the owner's name.
FIXTURE_SETTINGS = {
    "code_dirs": ["app", "scripts", "tests", "conf"],
    "interpreter": "python3",
    "approver": "Owner",
    "invariants_heading": "## Invariants",
    "strategist_documents": ["notes/"],
}


def settings_text(**changes) -> str:
    return json.dumps({**FIXTURE_SETTINGS, **changes})


def tree(tmp_path, files=None, remove=()):
    base = {rel: "" for rel in NAMED_SOURCES}
    base.update({
        SETTINGS_REL: settings_text(),
        PROMPT: "",
        ".ai-context/templates/t.md": "",
        ".claude/commands/c.md": "",
        ".claude/agents/a.md": "",
        "tests/t.py": "",
    })
    base.update(files or {})
    for rel in remove:
        base.pop(rel, None)
    for rel, text in base.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    return tmp_path


def run(tmp_path, files=None, remove=()):
    return check(tree(tmp_path, files, remove))


# ---- anchors
def test_a_heading_is_an_anchor(tmp_path):
    """Stop collecting headings and every citation of a heading fails."""
    out = run(tmp_path, {DEV_README: "# T\n\n## Alpha\n", PROMPT: cite(DEV_README, "Alpha") + "\n" + cite(DEV_README, "Beta") + "\n"})
    assert out == [no_anchor(PROMPT, 2, "Beta", DEV_README)]


def test_bold_lead_in_after_a_bullet_marker_is_an_anchor(tmp_path):
    """Drop the list-marker allowance and a bold name opening a bullet stops resolving."""
    out = run(tmp_path, {DEV_README: "- **Alpha** body\n", PROMPT: cite(DEV_README, "Alpha") + "\n"})
    assert out == []


def test_bold_lead_in_after_a_number_marker_is_an_anchor(tmp_path):
    """The numbered and lettered markers are separate from the bullet ones in the allowance."""
    out = run(tmp_path, {DEV_README: "1. **Alpha** body\n\n2a. **Beta** body\n", PROMPT: cite(DEV_README, "Alpha", "Beta") + "\n"})
    assert out == []


def test_a_list_item_inside_a_paragraph_is_an_anchor_by_its_marker(tmp_path):
    """A list item need not follow a blank line: its marker alone makes its bold an anchor."""
    out = run(tmp_path, {DEV_README: "intro\n- **Alpha** a\n- **Beta** b\n", PROMPT: cite(DEV_README, "Alpha", "Beta") + "\n"})
    assert out == []


def test_bold_lead_in_opening_a_paragraph_is_an_anchor(tmp_path):
    """Stop collecting bold and every bold-named section stops resolving."""
    out = run(tmp_path, {DEV_README: "text\n\n**Alpha** body\n", PROMPT: cite(DEV_README, "Alpha") + "\n"})
    assert out == []


def test_bold_lead_in_drops_a_trailing_period_or_colon(tmp_path):
    """Keep the stop and a bold name written with a trailing period no longer matches its citation."""
    out = run(tmp_path, {DEV_README: "**Alpha.** body\n\n**Beta:** body\n", PROMPT: cite(DEV_README, "Alpha", "Beta") + "\n"})
    assert out == []


def test_a_bold_lead_in_may_wrap_across_lines(tmp_path):
    """A name broken over two lines is one name; collapsing is what makes it match."""
    out = run(tmp_path, {DEV_README: "**Alpha\nBeta** body\n", PROMPT: cite(DEV_README, "Alpha Beta") + "\n"})
    assert out == []


def test_bold_in_the_middle_of_a_paragraph_is_no_anchor(tmp_path):
    """Accept bold anywhere and every emphasised phrase becomes a section name."""
    out = run(tmp_path, {DEV_README: "some **Alpha** words\n", PROMPT: cite(DEV_README, "Alpha") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Alpha", DEV_README)]


def test_bold_opening_a_continuation_line_is_no_anchor(tmp_path):
    """Only the first line of a paragraph counts, not any line that happens to start with bold."""
    out = run(tmp_path, {DEV_README: "first line\n**Alpha** body\n", PROMPT: cite(DEV_README, "Alpha") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Alpha", DEV_README)]


def test_bold_in_a_table_row_is_no_anchor(tmp_path):
    """A table row is its own paragraph and its bold cell is data, not a section."""
    out = run(tmp_path, {DEV_README: "| **Alpha** | x |\n", PROMPT: cite(DEV_README, "Alpha") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Alpha", DEV_README)]


def test_a_table_row_is_its_own_paragraph(tmp_path):
    """A table row is a unit of its own, apart from the text before it and the text after it.

    Merge a row with its neighbours and a quote left open in one row closes in the next, reading
    a false section name. Drop the text before a row and its citation goes unread. Keep that text
    open past the row and a quote it leaves open closes in the text after.
    """
    before = cite(DEV_README, "Beta") + "\n" + DEV_README + ", " + Q + "Gamma\n"
    rows = "| " + DEV_README + ", " + Q + "Unclosed name |\n| other cell " + Q + " |\n"
    after = "rest" + Q + " of the text\n"
    out = run(tmp_path, {DEV_README: "## Alpha\n", PROMPT: before + rows + after})
    assert out == [no_anchor(PROMPT, 1, "Beta", DEV_README)]


def test_a_name_that_is_only_the_head_of_a_heading_fails(tmp_path):
    """Accept a prefix and a rename that appends words passes while the old citation is stale."""
    out = run(tmp_path, {DEV_README: "## Alpha Beta\n", PROMPT: cite(DEV_README, "Alpha") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Alpha", DEV_README)]


def test_a_case_only_difference_fails(tmp_path):
    """Fold case and a heading re-cased in a rename leaves its old citations passing."""
    out = run(tmp_path, {DEV_README: "## Alpha Beta\n", PROMPT: cite(DEV_README, "alpha beta") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "alpha beta", DEV_README)]


def test_a_name_shared_by_a_heading_and_a_bold_lead_in_fails(tmp_path):
    """Keep anchors as a set and a heading renamed while a bullet opens with its words passes.

    Every citation of the heading then resolves to the bullet. Two anchors by one name make every
    citation of it ambiguous, so each fails.
    """
    out = run(tmp_path, {DEV_README: "## Alpha\n\n- **Alpha** body\n", PROMPT: cite(DEV_README, "Alpha") + "\n"})
    assert out == [shared(PROMPT, 1, "Alpha", DEV_README, 2)]


def test_every_anchor_of_a_name_is_counted(tmp_path):
    """Count each heading and each bold lead-in, and report the number.

    A heading after a bold lead-in of the same name must still add one, or the second heading
    hides the duplicate; a fixed number in the message stops saying how many places share it.
    """
    readme = "## Alpha\n\n- **Alpha** b\n\n## Alpha\n"
    out = run(tmp_path, {DEV_README: readme, PROMPT: cite(DEV_README, "Alpha") + "\n"})
    assert out == [shared(PROMPT, 1, "Alpha", DEV_README, 3)]


def test_a_name_that_exists_only_in_another_file_fails(tmp_path):
    """Search every file and a citation passes against a section that moved elsewhere."""
    out = run(tmp_path, {DEV_README: "## Alpha\n", "docs/other.md": "## Beta\n", PROMPT: cite("docs/other.md", "Alpha") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Alpha", "docs/other.md")]


def test_a_named_file_that_is_missing_fails_twice_over(tmp_path):
    """Skip a missing file and a deleted document leaves its section citations passing.

    The path itself also fails, so the single removal is reported as both of its breaks.
    """
    out = run(tmp_path, {PROMPT: cite("docs/gone.md", "Alpha") + "\n"})
    assert out == [
        no_path(PROMPT, 1, "docs/gone.md"),
        no_file(PROMPT, 1, "Alpha", "docs/gone.md"),
    ]


def test_a_comma_chain_checks_every_member(tmp_path):
    """Read only the head of a chain and a later member can be renamed unseen."""
    out = run(tmp_path, {DEV_README: "## Alpha\n", PROMPT: cite(DEV_README, "Alpha", "Beta") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Beta", DEV_README)]


def test_an_and_chain_checks_every_member(tmp_path):
    """Chain by comma only and a name joined with the word and is never read."""
    out = run(tmp_path, {DEV_README: "## Alpha\n", PROMPT: cite(DEV_README, "Alpha", "Beta", joiner=" and ") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Beta", DEV_README)]


def test_a_comma_then_and_chain_checks_the_last_member(tmp_path):
    """A list written with a comma before the word and is one chain, not two."""
    out = run(tmp_path, {DEV_README: "## Alpha\n", PROMPT: cite(DEV_README, "Alpha", "Beta", joiner=", and ") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Beta", DEV_README)]


def test_the_loop_step_form_names_the_loop_file(tmp_path):
    """Do not read the loop-step form and its citations name no file and are never checked."""
    out = run(tmp_path, {LOOP: "## The loop\n\n9. x\n\n## Alpha\n", PROMPT: "see loop step " + str(9) + ", " + q("Alpha") + " and " + q("Beta") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Beta", LOOP)]


def test_the_bare_word_readme_is_the_development_readme(tmp_path):
    """Map the word to the root README and every self-citation of that file fails."""
    out = run(tmp_path, {DEV_README: "## Alpha\n", "README.md": "## Other\n", PROMPT: cite("README", "Alpha") + "\n"})
    assert out == []


def test_the_bare_word_session_is_the_session_file_under_ai_context(tmp_path):
    """Map it to a root SESSION.md and a citation of the session file resolves nowhere."""
    out = run(tmp_path, {SESSION: "## Alpha\n", PROMPT: cite("SESSION.md", "Alpha") + "\n"})
    assert out == []


def test_the_root_claude_file_is_a_token(tmp_path):
    """Do not read the token and a renamed CLAUDE.md section is never found."""
    out = run(tmp_path, {CLAUDE: "## Alpha\n", PROMPT: cite(CLAUDE, "Alpha") + "\n" + cite(CLAUDE, "Beta") + "\n"})
    assert out == [no_anchor(PROMPT, 2, "Beta", CLAUDE)]


def test_a_backticked_path_token_is_read(tmp_path):
    """Do not read path tokens and every citation of a development document is skipped."""
    out = run(tmp_path, {"docs/other.md": "## Alpha\n", PROMPT: "see `docs/other.md`" + ", " + q("Beta") + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Beta", "docs/other.md")]


def test_curly_quotes_are_read(tmp_path):
    """Straight quotes only and every citation written with curly quotes is skipped."""
    out = run(tmp_path, {DEV_README: "## Alpha\n", PROMPT: DEV_README + ", " + LQ + "Beta" + RQ + "\n"})
    assert out == [no_anchor(PROMPT, 1, "Beta", DEV_README)]


def test_html_entities_and_tags_are_decoded(tmp_path):
    """Skip unescaping and the page's quote entities leave its citations unread; skip the tag strip and
    a path inside a code tag keeps its closing tag and is dropped as a pattern."""
    page = (
        "<p><code>" + DEV_README + "</code>, &ldquo;Beta &amp; more&rdquo;</p>\n"
        "<p>see <code>docs/gone.md</code> here</p>\n"
    )
    out = run(tmp_path, {DEV_README: "## Alpha\n", "docs/contraccord.html": page})
    assert out == [
        no_anchor("docs/contraccord.html", 1, "Beta & more", DEV_README),
        no_path("docs/contraccord.html", 2, "docs/gone.md"),
    ]


def test_a_fenced_block_is_neither_source_nor_anchor(tmp_path):
    """Read fenced blocks and example text becomes a section name and a citation to check."""
    readme = "```\n## Fake\n```\n"
    prompt = "```\n" + cite(DEV_README, "Nope") + "\n```\n"
    out = run(tmp_path, {DEV_README: readme, PROMPT: prompt + cite(DEV_README, "Fake") + "\n"})
    assert out == [no_anchor(PROMPT, 4, "Fake", DEV_README)]


def test_a_python_source_is_read_for_sections_not_for_paths(tmp_path):
    """Skip .py and test docstrings stop being checked; read their paths and fixture data fails."""
    text = "x = 1\n# " + cite(CLAUDE, "Beta") + "\n# docs/gone.md\n"
    out = run(tmp_path, {CLAUDE: "## Alpha\n", "tests/t.py": text})
    assert out == [no_anchor("tests/t.py", 2, "Beta", CLAUDE)]


def test_a_wrapped_citation_collapses_whitespace(tmp_path):
    """Do not collapse and a name wrapped over a line, or a heading with two spaces, never matches."""
    prompt = DEV_README + ",\n" + Q + "Alpha\nBeta" + Q + "\n"
    out = run(tmp_path, {DEV_README: "## Alpha  Beta\n", PROMPT: prompt})
    assert out == []


# ---- numbered pointers
def items(kind, n, copies):
    """The text of a locator holding item `n` `copies` times, per kind."""
    if kind == "loop step":
        return LOOP, "## The loop\n\n" + (str(n) + ". item\n") * copies + "\n## After\n"
    if kind == "trigger":
        body = ("     " + str(n) + ". item\n") * copies
        return LOOP, "   - **Escalation triggers.** each\n" + body + "   - **When in doubt**\n"
    if kind == "standing constraint":
        return DEV_README, "## Four standing constraints on proving a protection\n\n" + (str(n) + ". item\n") * copies
    if kind == "principle":
        return RULES, ("### " + str(n) + ". Title\n") * copies
    if kind == "development principle":
        return DEV_PRINCIPLES, ("### " + str(n) + ". Title\n") * copies
    if kind == "invariant":
        return CLAUDE, "## Invariants — do not relax\n\n" + (str(n) + ". item\n") * copies
    if kind == "open-work row":
        return OPEN_WORK, ("| " + str(n) + " | x |\n") * copies
    if kind == "decision":
        return LOG, ("| R" + str(n) + " | x |\n") * copies
    if kind == "command":
        return ".claude/commands/c.md", (str(n) + ". item\n") * copies
    raise AssertionError(kind)


POINTERS = {
    "loop step": ("loop step ", "loop step"),
    "trigger": ("trigger ", "trigger"),
    "standing constraint": ("standing constraint ", "standing constraint"),
    "principle": ("principle ", "principle"),
    "development principle": ("development principle ", "development principle"),
    "invariant": ("invariant ", "invariant"),
    "open-work row": ("open-work row ", "open-work row"),
    "decision": ("see R", "decision"),
    "command": (".claude/commands/c.md step ", ".claude/commands/c.md step"),
}


def pointer(kind, n):
    return POINTERS[kind][0] + str(n)


def label(kind, n):
    return ("R" + str(n)) if kind == "decision" else str(n)


@pytest.mark.parametrize("kind", sorted(POINTERS))
def test_a_numbered_item_present_once_resolves(tmp_path, kind):
    """Point any locator at an empty section and the item it should find is reported missing."""
    rel, text = items(kind, 1, 1)
    assert run(tmp_path, {rel: text, PROMPT: pointer(kind, 1) + "\n"}) == []


@pytest.mark.parametrize("kind", sorted(POINTERS))
def test_a_numbered_item_that_is_missing_fails(tmp_path, kind):
    """Count at most one and a pointer to a deleted item passes."""
    rel, text = items(kind, 2, 1)
    out = run(tmp_path, {rel: text, PROMPT: pointer(kind, 1) + "\n"})
    assert out == [wrong_count(PROMPT, 1, POINTERS[kind][1], label(kind, 1), 0)]


# A decision row is in a source file, so a duplicate also reports its own two rows: tested below.
@pytest.mark.parametrize("kind", sorted(set(POINTERS) - {"decision"}))
def test_a_numbered_item_that_is_duplicated_fails(tmp_path, kind):
    """Count at least one and a renumbering that leaves two items under one number passes."""
    rel, text = items(kind, 1, 2)
    out = run(tmp_path, {rel: text, PROMPT: pointer(kind, 1) + "\n"})
    assert out == [wrong_count(PROMPT, 1, POINTERS[kind][1], label(kind, 1), 2)]


def test_a_lettered_loop_sub_item_is_located(tmp_path):
    """The sub-items of the idea step carry a letter and are pointed at by it."""
    text = "## The loop\n\n1. a\n   - **2a. Triage.** x\n"
    out = run(tmp_path, {LOOP: text, PROMPT: "loop step " + "2a and loop step " + "2b\n"})
    assert out == [wrong_count(PROMPT, 1, "loop step", "2b", 0)]


def test_a_trigger_is_found_only_under_its_own_bullet(tmp_path):
    """The numbered items after the next bullet are not triggers."""
    text = "   - **Escalation triggers.** x\n     1. a\n   - **Next**\n     2. b\n"
    out = run(tmp_path, {LOOP: text, PROMPT: "trigger " + "1 and trigger " + "2\n"})
    assert out == [wrong_count(PROMPT, 1, "trigger", "2", 0)]


def test_every_number_in_a_list_is_checked(tmp_path):
    """Check the first number only and the others in a list can point at nothing."""
    out = run(tmp_path, {RULES: "### 1. A\n", PROMPT: "principles " + "1, 2 and " + "3\n"})
    assert out == [
        wrong_count(PROMPT, 1, "principle", "2", 0),
        wrong_count(PROMPT, 1, "principle", "3", 0),
    ]


def test_a_range_checks_its_first_end(tmp_path):
    """Drop the first endpoint and a range whose start was removed passes."""
    out = run(tmp_path, {RULES: "### 3. A\n", PROMPT: "principles " + "2 to " + "3\n"})
    assert out == [wrong_count(PROMPT, 1, "principle", "2", 0)]


def test_a_range_checks_its_last_end(tmp_path):
    """Drop the last endpoint and a range whose end was removed passes."""
    out = run(tmp_path, {RULES: "### 2. A\n", PROMPT: "principles " + "2-" + "3\n"})
    assert out == [wrong_count(PROMPT, 1, "principle", "3", 0)]


def test_the_inner_numbers_of_a_range_are_not_checked(tmp_path):
    """The documented limit: a range is its two ends, so the middle may be absent."""
    out = run(tmp_path, {RULES: "### 2. A\n### 4. B\n", PROMPT: "principles " + "2 to " + "4\n"})
    assert out == []


def test_a_year_after_a_pointer_is_not_a_second_number(tmp_path):
    """A pointer followed by a comma and a date must not read the year as an item."""
    out = run(tmp_path, {RULES: "### 1. A\n", PROMPT: "principle " + "1, 2026-10-01\n"})
    assert out == []


def test_an_invariant_number_with_a_leading_zero_is_not_read(tmp_path):
    """Allow a leading zero and an ideas-log label written that way fails as a missing invariant."""
    assert run(tmp_path, {PROMPT: "invariant " + "014\n"}) == []


def test_a_bare_constraint_is_not_read(tmp_path):
    """Read bare constraints and an archived plan's own constraint numbering fails."""
    assert run(tmp_path, {PROMPT: "constraint " + "3\n"}) == []


def test_a_bare_row_is_read_only_inside_the_open_work_file(tmp_path):
    """Read bare rows everywhere and any prose about a table row elsewhere fails."""
    out = run(tmp_path, {PROMPT: "row " + "7\n", OPEN_WORK: "| 1 | x |\n\nsee row " + "7\n"})
    assert out == [wrong_count(OPEN_WORK, 3, "open-work row", "7", 0)]


def test_a_command_step_starting_with_zero_is_not_read(tmp_path):
    """Allow a leading zero and an old plan's zero-padded step fails against a command."""
    assert run(tmp_path, {PROMPT: ".claude/commands/c.md step " + "08\n"}) == []


def test_a_decision_number_duplicated_in_the_log_fails(tmp_path):
    """Count at least one and two log rows under one number pass, with every pointer to it.

    The log is a source too, so each of its two rows reads its own number as well.
    """
    out = run(tmp_path, {LOG: ("| R" + "5 | x |\n") * 2, PROMPT: "see R" + "5\n"})
    assert out == [
        wrong_count(LOG, 1, "decision", "R" + "5", 2),
        wrong_count(LOG, 2, "decision", "R" + "5", 2),
        wrong_count(PROMPT, 1, "decision", "R" + "5", 2),
    ]


# ---- the two principle kinds
DEV_ONE = "### " + "1. Title\n"


def test_a_development_principle_is_not_found_in_the_project_file(tmp_path):
    """Read the project list for this kind and a pointer aims at the wrong principle, suite green."""
    out = run(tmp_path, {RULES: DEV_ONE, PROMPT: "development principle " + "1\n"})
    assert out == [wrong_count(PROMPT, 1, "development principle", "1", 0)]


def test_a_project_principle_is_not_found_in_the_development_file(tmp_path):
    """Read the development list for this kind and a project principle that was removed still resolves."""
    out = run(tmp_path, {DEV_PRINCIPLES: DEV_ONE, PROMPT: "principle " + "1\n"})
    assert out == [wrong_count(PROMPT, 1, "principle", "1", 0)]


def test_the_word_development_keeps_the_number_from_the_project_list(tmp_path):
    """Read the number as a project principle too and this pointer is reported missing from that list."""
    out = run(tmp_path, {DEV_PRINCIPLES: DEV_ONE, PROMPT: "development principle " + "1\n"})
    assert out == []


def test_each_list_counts_only_its_own_file(tmp_path):
    """Count both files in one list and the numbers they share exist twice, so every pointer fails."""
    out = run(tmp_path, {
        RULES: DEV_ONE,
        DEV_PRINCIPLES: DEV_ONE,
        PROMPT: "principle " + "1\ndevelopment principle " + "1\n",
    })
    assert out == []


def test_a_capitalised_development_principle_is_that_kind(tmp_path):
    """A sentence opening with the word is the same pointer; miss the capital and it reads as a project one."""
    out = run(tmp_path, {DEV_PRINCIPLES: DEV_ONE, PROMPT: "Development principle " + "1\n"})
    assert out == []


def test_a_capitalised_project_principle_is_read(tmp_path):
    """A sentence opening with the word is a pointer; miss the capital and it goes unread."""
    out = run(tmp_path, {PROMPT: "Principle " + "1\n"})
    assert out == [wrong_count(PROMPT, 1, "principle", "1", 0)]


def test_a_development_principle_wrapped_over_an_indented_line_is_that_kind(tmp_path):
    """The rules wrap with an indent; a single-space match would read this as a project principle."""
    out = run(tmp_path, {DEV_PRINCIPLES: DEV_ONE, PROMPT: "- a development\n  principle " + "1\n"})
    assert out == []


def test_every_number_of_a_development_list_is_checked(tmp_path):
    """Read the singular only and a list of this kind goes unread."""
    out = run(tmp_path, {DEV_PRINCIPLES: DEV_ONE, PROMPT: "development principles " + "1 and " + "2\n"})
    assert out == [wrong_count(PROMPT, 1, "development principle", "2", 0)]


def test_a_sentence_citing_both_kinds_checks_each_against_its_own_file(tmp_path):
    """Let a list run across the word and the second number is read in the first kind's file."""
    out = run(tmp_path, {
        RULES: DEV_ONE,
        DEV_PRINCIPLES: "### " + "2. Title\n",
        PROMPT: "principle " + "1 and development principle " + "2\n",
    })
    assert out == []


def test_a_word_ending_in_principle_is_not_read(tmp_path):
    """Drop the word boundary and a number after any longer word is reported as a missing principle."""
    assert run(tmp_path, {PROMPT: "subprinciple " + "1\n"}) == []


def test_a_number_wrapped_onto_the_next_line_is_read(tmp_path):
    """The rules wrap anywhere; a single-space match would leave this pointer unread."""
    out = run(tmp_path, {PROMPT: "- principle\n  " + "1\n"})
    assert out == [wrong_count(PROMPT, 1, "principle", "1", 0)]


def test_the_development_file_is_a_source(tmp_path):
    """Leave it off the source list and a broken pointer inside it goes unread."""
    out = run(tmp_path, {DEV_PRINCIPLES: "principle " + "1\n"})
    assert out == [wrong_count(DEV_PRINCIPLES, 1, "principle", "1", 0)]


# ---- the old principles file, while the new folder is absent
OTHER = PRINCIPLES_DIR + "/other.md"
OLD_FULL = "## The rules\n\n" + DEV_ONE + "\n## The log\n\n| R" + "5 | x |\n"


def test_an_unmigrated_project_is_checked_against_the_old_file(tmp_path):
    """Drop the fallback at any use and a project that updates before it migrates goes red."""
    out = run(tmp_path, {
        PRINCIPLES: OLD_FULL,
        PROMPT: cite(RULES, "The rules") + "\n" + cite(LOG, "The log") + "\n"
        + "principle " + "1\nsee R" + "5\n",
    }, remove=(RULES, LOG))
    assert out == []


def test_the_fallback_reports_what_the_old_file_lacks(tmp_path):
    """Skip the new files instead of redirecting them and a broken pointer passes unseen."""
    out = run(tmp_path, {
        PRINCIPLES: OLD_FULL,
        PROMPT: cite(RULES, "Gone") + "\n" + cite(LOG, "Gone") + "\n"
        + "principle " + "2\nsee R" + "6\n",
    }, remove=(RULES, LOG))
    assert out == [
        no_anchor(PROMPT, 1, "Gone", RULES),
        no_anchor(PROMPT, 2, "Gone", LOG),
        wrong_count(PROMPT, 3, "principle", "2", 0),
        wrong_count(PROMPT, 4, "decision", "R" + "6", 0),
    ]


def test_no_other_path_in_the_new_folder_falls_back(tmp_path):
    """Redirect the folder instead of the two files and any path in it passes."""
    out = run(tmp_path, {PRINCIPLES: OLD_FULL, PROMPT: OTHER + "\n" + PRINCIPLES_DIR + "/\n"}, remove=(RULES, LOG))
    assert out == [no_path(PROMPT, 1, OTHER), no_path(PROMPT, 2, PRINCIPLES_DIR + "/")]


@pytest.mark.parametrize("present", [RULES, LOG, OTHER])
def test_a_folder_that_lacks_a_new_file_does_not_fall_back(tmp_path, present):
    """Fall back file by file and a new file lost after migrating is hidden by the old one."""
    sections = "## The rules\n\n## The log\n"
    out = run(tmp_path, {
        PRINCIPLES: sections,
        present: sections,
        PROMPT: cite(RULES, "The rules") + "\n" + cite(LOG, "The log") + "\n",
    }, remove={RULES, LOG} - {present})
    lines = []
    for n, rel, name in ((1, RULES, "The rules"), (2, LOG, "The log")):
        if rel != present:
            lines += [no_path(PROMPT, n, rel), no_file(PROMPT, n, name, rel)]
    gone = [rel + ": source missing" for rel in (LOG, RULES) if rel != present]
    assert out == gone + lines


def test_neither_the_new_files_nor_the_old_one_fails(tmp_path):
    """Pass over an absent folder and a project with no principles at all has a green check."""
    out = run(tmp_path, {
        PROMPT: cite(RULES, "The rules") + "\n" + cite(LOG, "The log") + "\n",
    }, remove=(RULES, LOG))
    assert out == [
        LOG + ": source missing",
        RULES + ": source missing",
        no_path(PROMPT, 1, RULES),
        no_file(PROMPT, 1, "The rules", RULES),
        no_path(PROMPT, 2, LOG),
        no_file(PROMPT, 2, "The log", LOG),
    ]


@pytest.mark.parametrize("absent", [(), (RULES, LOG)], ids=["migrated", "unmigrated"])
def test_the_old_file_is_read_while_it_exists(tmp_path, absent):
    """Leave it off the sources and a broken pointer inside it goes unread; read it under a new
    file's name and the failure names a file that is not there."""
    out = run(tmp_path, {PRINCIPLES: "docs/gone.md\n"}, remove=absent)
    assert out == [no_path(PRINCIPLES, 1, "docs/gone.md")]


# ---- paths
def test_a_path_to_a_file_or_a_directory_passes(tmp_path):
    """Files only and a pointer at a directory fails; a directory that does not exist must still fail."""
    out = run(tmp_path, {"docs/x.md": "", "conf/y.yaml": "", PROMPT: "see docs/x.md and app/ and docs/\n"})
    assert out == [no_path(PROMPT, 1, "app/")]


def test_a_missing_path_fails(tmp_path):
    """Do not read paths and a deleted file is still pointed at."""
    out = run(tmp_path, {PROMPT: "see `scripts/gone.py` here\n"})
    assert out == [no_path(PROMPT, 1, "scripts/gone.py")]


def test_a_pattern_path_is_skipped(tmp_path):
    """Read patterns and every glob, placeholder or elision in the documents fails."""
    text = "docs/*.md and app/<x>.py and docs/{a}.md and docs/NN.md and docs/a...b and docs/…\n"
    assert run(tmp_path, {PROMPT: text}) == []


def test_a_line_suffix_is_stripped(tmp_path):
    """Keep the suffix and every path:line pointer fails as a missing file."""
    out = run(tmp_path, {"docs/x.md": "", PROMPT: "docs/x.md:12 and docs/x.md:3-5 and docs/x.md:3–5\n"})
    assert out == []


def test_trailing_punctuation_is_stripped(tmp_path):
    """Keep it and every path at the end of a sentence fails."""
    out = run(tmp_path, {"docs/x.md": "", PROMPT: "(docs/x.md). Or docs/x.md; docs/x.md: and docs/x.md!\n"})
    assert out == []


def test_a_bold_closing_marker_is_stripped_from_a_path(tmp_path):
    """A path at the end of a bold span must not carry the marker into the lookup.

    The path is missing on purpose: a token left holding the marker would be dropped as a pattern
    and the break would go unreported.
    """
    out = run(tmp_path, {"docs/x.md": "", PROMPT: "**see docs/x.md** and **see docs/gone.md**.\n"})
    assert out == [no_path(PROMPT, 1, "docs/gone.md")]


def test_a_path_inside_a_longer_path_is_not_read(tmp_path):
    """A path under an untracked folder that merely contains a known directory name is not ours."""
    assert run(tmp_path, {PROMPT: "tasks/topic/docs/gone.md and ../docs/gone.md\n"}) == []


# ---- sources
def test_a_missing_named_source_is_a_failure(tmp_path):
    """Skip a missing source and deleting a governing document makes the check quietly smaller."""
    assert run(tmp_path, remove=(OPEN_WORK,)) == [OPEN_WORK + ": source missing"]


def test_a_glob_that_matches_nothing_is_a_failure(tmp_path):
    """Skip an empty glob and removing every agent definition makes the check quietly smaller."""
    out = run(tmp_path, remove=(".claude/agents/a.md",))
    assert out == [".claude/agents/*.md: no source matches"]


def test_failures_are_sorted_by_source_then_line_then_text(tmp_path):
    """The failure list is read by people and diffed by tests, so its order is fixed."""
    body = "\n\n" + "scripts/b.py\n" + "\n" * 7 + "scripts/a.py\n"
    out = run(tmp_path, {
        PROMPT: body,
        ".claude/agents/a.md": "app/z.py\n",
    })
    assert out == [
        no_path(PROMPT, 3, "scripts/b.py"),
        no_path(PROMPT, 11, "scripts/a.py"),
        no_path(".claude/agents/a.md", 1, "app/z.py"),
    ]


# ---- the settings file
def test_the_path_roots_are_the_development_directories_and_the_settings_code_directories(tmp_path):
    """Planted code directories replace the old ones, the four development directories stay, and a dot is literal.

    Ignore `code_dirs` and the planted folders' lines go unread; read a folder beside the settings'
    own, the fixture's or this repository's, and its line is reported; drop a development
    directory and its line goes unread; skip escaping and the dot in the planted dotted name
    matches the `X` in its sibling's line. This repository's folders are read from its settings
    deliberately, so that they are not written here.

    Every one of this repository's folders is a line, because the planted names are built longer
    than the longest of them and so cannot be one of them, whatever a project names; and the reader
    refuses an empty `code_dirs`, so at least one such line is always there. Planted names chosen
    by hand could not promise that: `src` was one, and in a project whose only code folder was
    `src` this test kept no line of that project's and passed with the check reading its folders
    beside the planted ones.

    Two known limits. A folder of this repository that is a development directory, or lies under
    one, is read through that directory, so its line is reported and this test fails unmutated,
    naming the path. And a folder whose name holds what the check skips as a pattern (`<`, `*`,
    `{`, `NN` or three dots) gives a line the check never reads, so for that folder this test
    cannot see it read beside the planted ones.
    """
    this_repository = READER.load(REPO / SETTINGS_REL).code_dirs
    stem = "planted" + "x" * max(len(d) for d in this_repository)
    planted = [stem, stem + ".core"]
    lines = [
        ".ai-context/gone.md",
        ".claude/gone.md",
        "docs/gone.md",
        ".resources/gone.md",
        stem + "/gone.py",
        stem + ".core/gone.py",
        stem + "Xcore/gone.py",
        "scripts/gone.py",
        *(d + "/gone.py" for d in this_repository),
    ]
    out = run(tmp_path, {
        SETTINGS_REL: settings_text(code_dirs=planted),
        PROMPT: "\n".join(lines) + "\n",
    })
    assert out == [no_path(PROMPT, i + 1, lines[i]) for i in range(6)]


def test_the_invariants_heading_comes_from_the_settings_file(tmp_path):
    """Keep the heading fixed to one project's and a project with another heading has no invariants.

    The planted heading differs from this project's, and an item after the other heading is not
    read, so a pointer to it fails. The heading's own line equals the setting in full, so this
    test does not show that the match is by prefix.
    """
    claude = "## Rules that hold\n\n1. a\n\n## Invariants — do not relax\n\n2. b\n"
    out = run(tmp_path, {
        SETTINGS_REL: settings_text(invariants_heading="## Rules that hold"),
        CLAUDE: claude,
        PROMPT: "invariant " + "1 and invariant " + "2\n",
    })
    assert out == [wrong_count(PROMPT, 1, "invariant", "2", 0)]


def test_a_missing_settings_file_fails_the_check(tmp_path):
    """Fall back to defaults and a tree without its settings is checked against another project's.

    The check stops through the reader's own error, which names the path it could not read.
    """
    root = tree(tmp_path, remove=(SETTINGS_REL,))
    with pytest.raises(READER.ProjectSettingsError) as caught:
        check(root)
    assert str(caught.value) == f"project settings: cannot read {root / SETTINGS_REL}"


def test_a_code_directory_ending_in_a_slash_is_reported(tmp_path):
    """The pattern would need two slashes, so every path under that folder would go unread, suite green."""
    out = run(tmp_path, {
        SETTINGS_REL: settings_text(code_dirs=["src/"]),
        PROMPT: "src/gone.py\n",
    })
    assert out == [SETTINGS_REL + ": code_dirs entry 'src/' ends with a slash, so no path under it is read"]
