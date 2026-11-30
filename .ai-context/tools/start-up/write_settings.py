r"""Write a new project's settings from an approved proposal, and refuse a bad proposal by exit code.

Start-up's design has the model propose and a script write. A refusal held only in a command's text
is a request to the model; here the script holds every refusal. It makes no model call and no
network call.

Two forms, and nothing else. Any other argument list, an empty argument included, exits 2 with a
fixed message that does not echo it and writes nothing.
- `write_settings.py` checks the proposal and prints what it would write, as a unified diff per
  changed file. It writes nothing.
- `write_settings.py --approve` checks the same and writes.

The flag is passed by whoever runs the script. The harness cannot tell whether the owner approved:
the flag is a word on a command line, not the owner's approval. That is why this script's
writing form is run by the owner himself, and why it is not on the approved-tools list.

Exit codes: 0 done (printed or written); 1 refused, every reason on standard error one line each,
prefixed `write_settings refused: `, and nothing written; 2 usage.

The proposal is `tasks/start-up-proposal.md`, fixed, in the project this file is installed in (the
folder three levels above it). Text before the first line starting `## ` is ignored: it is for
the owner's notes. Then exactly four sections, in this order, each opened by a line equal to:
- `## Settings`: blank lines and one fenced block, opened by a line equal to ```json and closed
  by a line equal to ```, and nothing else. The block's text goes to the shared reader's
  `parse`, so every check the reader makes applies, with its own message.
- `## Project parameters`, `## Invariants`, `## This project's protected files`: each body is the
  lines up to the next `## ` line, with leading and trailing blank lines dropped.
A missing file, or a missing, extra or reordered section, or a Settings section without exactly
one block, is a refusal that names what was found.

What is written, with `--approve`, in this order:
1. `.ai-context/project.json`: the parsed settings, re-serialised in the reader's key order with
   `json.dumps(indent=2, ensure_ascii=False)`, so the file holds exactly what the reader reads.
2. `CLAUDE.md`, three sections only: the line equal to `## Project parameters`, the line equal to
   `## This project's protected files`, and the line that starts with `invariants_heading`. A
   target present once keeps its heading line byte for byte and has its region (the lines after
   it up to, not including, the next line starting `# ` or `## `, or the end of the file; a `###`
   line is inside) replaced by a blank line, the proposal's body, and a blank line when another
   heading follows. A target absent is appended at the end. New lines use the heading line's
   ending; an appended section uses the ending of the file's first line, or `\n`. Every other byte
   is unchanged.
3. `.ai-context/SESSION.md`: the first line starting `Written: ` is replaced whole, keeping its
   ending, by `Written: <date and time> UTC by start-up. Reason: on demand (project settings
   written).` Nothing else is touched.
4. `.ai-context/started`, last: `<date and time> UTC` and a line ending. An interrupted run leaves
   no marker, so a re-run finishes it.
Every check and every new byte is decided before the first write.

The refusals, all collected and printed together, none stopping the others:
- The marker `.ai-context/started` exists. Without it the writing form would be a standing path
  by which the main session rewrites the settings file the edit guard refuses it by name. The
  owner deletes the marker by hand to run start-up again.
- The proposal's interpreter differs from the one in the project's current
  `.ai-context/project.json`. The interpreter is also written into the hook commands in
  `.claude/settings.json`, which this script does not rewrite, so changing it here alone turns the
  suite red and leaves the hooks on a stale interpreter. It is set at install. A current file
  that does not load is refused with the reader's message.
- The approver does not match `[^\x00-\x20,|]+(?: [^\x00-\x20,|]+)*` in full: words of no
  space, comma, pipe or control character joined by single spaces, none leading or trailing. A
  comma makes `<approver>, YYYY-MM-DD` ambiguous; a pipe splits a table cell of the approved-tools list; a
  control character breaks the line it is written on; an empty word is no name.
- A `code_dirs` entry, any one of them, that holds a backslash, is not a folder under the project,
  or is not that folder's own canonical path. The last refuses a trailing slash, `.`, `..`, a
  doubled slash, an absolute path, a link or junction, and a case that differs from disk. A
  folder that does not exist is refused because start-up creates no folder.
- A `strategist_documents` entry that lies under, or contains, a code folder or one of the
  development system's folders (`.ai-context`, `.claude`, `tasks`), compared by whole segments and
  without case. The edit guard reads that list, so such an entry opens code to the main session.
  This is a copy of the rule `tests/test_strategist_edit_guard.py` applies after the fact, and
  `tests/test_start_up_settings_writer.py` keeps the two equal.
- An `invariants_heading` that does not start with `## ` or holds a character below `0x20`.
- Two of the three target headings matched by one line of `CLAUDE.md`, or one target matched by
  more than one line.
- `CLAUDE.md` or `.ai-context/SESSION.md` missing or not UTF-8, or `SESSION.md` without a line
  starting `Written: `. Install seeds both; this script creates neither.

Limits.
- A wrapped `Written:` paragraph keeps its continuation lines; the seed is one line.
- A `## ` line inside a fenced block, in `CLAUDE.md` or the proposal, is read as a heading.
- A duplicated JSON key in the Settings block keeps its last value, as the reader does.
- The code-directories line and the cited bold lead-ins of the Project parameters body are not
  checked here; the suite checks both after the write.
- It does not check that the git tree is clean; the caller commits or reverts.
- A target heading line that is the file's last line and has no line ending gets one added.
- Run and tested on Python 3.14 and on Windows only.

Stdlib only.
"""
from __future__ import annotations

import difflib
import importlib.util
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
READER = Path(__file__).resolve().parent.parent / "project-settings" / "project_settings.py"

PROPOSAL_REL = "tasks/start-up-proposal.md"
SETTINGS_REL = ".ai-context/project.json"
CLAUDE_REL = "CLAUDE.md"
SESSION_REL = ".ai-context/SESSION.md"
MARKER_REL = ".ai-context/started"

USAGE = (
    "write_settings.py takes no argument, or --approve alone; it writes the project's settings "
    "from tasks/start-up-proposal.md."
)
REFUSED = 1
USAGE_EXIT = 2

SECTIONS = ("## Settings", "## Project parameters", "## Invariants", "## This project's protected files")
PARAMETERS = "## Project parameters"
PROTECTED = "## This project's protected files"
SETTINGS_SHOWN = PROPOSAL_REL + ", section Settings"
APPROVER = re.compile(r"[^\x00-\x20,|]+(?: [^\x00-\x20,|]+)*")
DEVELOPMENT_FOLDERS = (".ai-context", ".claude", "tasks")


def _load_reader():
    spec = importlib.util.spec_from_file_location("project_settings_for_write", READER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write(path: Path, data: bytes) -> None:
    path.write_bytes(data)


def _split(text: str) -> list[str]:
    """Lines with their endings kept; only CR, LF and CRLF end a line, so joining them restores
    the text byte for byte."""
    return re.findall(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+", text)


def _eol(line: str) -> str:
    return line[len(line.rstrip("\r\n")):]


def _bare(line: str) -> str:
    return line.rstrip("\r\n")


def _read_text(path: Path) -> str | None:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def document_overlap_errors(documents, code_dirs) -> list[str]:
    """A copy of the rule in tests/test_strategist_edit_guard.py, message text unchanged: an entry
    overlaps a folder when, split on "/" without a trailing slash and casefolded, either is a run
    of whole segments at the start of the other. The folders include the development system's
    own, so a project cannot widen them through its own list."""
    def segments(path: str) -> list[str]:
        return path.removesuffix("/").casefold().split("/")

    errors = []
    for entry in documents:
        e = segments(entry)
        for folder in [*code_dirs, *DEVELOPMENT_FOLDERS]:
            f = segments(folder)
            lies_under = e[:len(f)] == f
            contains = f[:len(e)] == e
            if lies_under or contains:
                errors.append(f"strategist_documents entry {entry!r} overlaps {folder!r}")
    return errors


def _parse_proposal(text: str, errors: list[str]):
    """(settings block text, {heading: body lines}) or None, with the reason in `errors`."""
    lines = [_bare(l) for l in _split(text)]
    heads = [i for i, l in enumerate(lines) if l.startswith("## ")]
    found = [lines[i] for i in heads]
    if found != list(SECTIONS):
        errors.append(f"{PROPOSAL_REL}: expected the sections {list(SECTIONS)} in this order, "
                      f"found {found}")
        return None
    bodies = {}
    for n, start in enumerate(heads):
        end = heads[n + 1] if n + 1 < len(heads) else len(lines)
        body = lines[start + 1:end]
        while body and not body[0].strip():
            body.pop(0)
        while body and not body[-1].strip():
            body.pop()
        bodies[lines[start]] = body

    blocks, current, stray = [], None, False
    for line in bodies["## Settings"]:
        if current is None:
            if line == "```json":
                current = []
            elif line.strip():
                stray = True
        elif line == "```":
            blocks.append(current)
            current = None
        else:
            current.append(line)
    if len(blocks) != 1 or stray or current is not None:
        errors.append(
            f"{SETTINGS_SHOWN}: expected one json block and nothing else, found {len(blocks)} "
            f"block(s){', text outside a block' if stray else ''}"
            f"{', an unclosed block' if current is not None else ''}"
        )
        return None
    return "\n".join(blocks[0]), bodies


def _code_dir_errors(root: Path, code_dirs) -> list[str]:
    errors = []
    base = str(root.resolve())
    for d in code_dirs:
        if "\\" in d:
            errors.append(f"code_dirs entry {d!r} must use forward slashes")
        if not (root / d).is_dir():
            errors.append(f"code_dirs entry {d!r} is not a folder in the project; "
                          "start-up creates no folder")
        elif str((root / d).resolve()) != base + os.sep + d.replace("/", os.sep):
            errors.append(f"code_dirs entry {d!r} is not the canonical path of a folder inside "
                          "the project (a trailing slash, '.', '..', a doubled slash, an "
                          "absolute path, a link or a different case)")
    return errors


def _new_claude(text: str, headings: dict, bodies: dict) -> str:
    """CLAUDE.md with its three sections replaced or appended; every other byte unchanged."""
    lines = _split(text)
    first_eol = _eol(lines[0]) if lines and _eol(lines[0]) else "\n"
    targets = [
        (headings["parameters"], lambda b: b == headings["parameters"], bodies["parameters"]),
        (headings["invariants"], lambda b: b.startswith(headings["invariants"]), bodies["invariants"]),
        (headings["protected"], lambda b: b == headings["protected"], bodies["protected"]),
    ]
    at, absent = {}, []
    for heading, matches, body in targets:
        hits = [i for i, l in enumerate(lines) if matches(_bare(l))]
        if hits:
            at[hits[0]] = body
        else:
            absent.append((heading, body))

    out, i = [], 0
    while i < len(lines):
        if i not in at:
            out.append(lines[i])
            i += 1
            continue
        eol = _eol(lines[i]) or first_eol
        out.append(_bare(lines[i]) + eol)
        j = i + 1
        while j < len(lines) and not lines[j].startswith(("# ", "## ")):
            j += 1
        out.append(eol)
        out.extend(b + eol for b in at[i])
        if j < len(lines):
            out.append(eol)
        i = j
    result = "".join(out)
    for heading, body in absent:
        if result and result[-1] not in "\r\n":
            result += first_eol
        result += first_eol + heading + first_eol + first_eol
        result += "".join(b + first_eol for b in body)
    return result


def _new_session(text: str, stamp: str) -> str | None:
    lines = _split(text)
    for i, line in enumerate(lines):
        if line.startswith("Written: "):
            lines[i] = (f"Written: {stamp} UTC by start-up. "
                        f"Reason: on demand (project settings written).{_eol(line)}")
            return "".join(lines)
    return None


def _diff(rel: str, old: str, new: str) -> str:
    out = []
    for line in difflib.unified_diff(_split(old), _split(new), fromfile=f"a/{rel}", tofile=f"b/{rel}"):
        out.append(line if line.endswith("\n") else line + "\n")
    return "".join(out)


def _decide(root: Path, stamp: str):
    """(errors, writes) where writes is [(rel, old text or None, new text)]. Nothing is written."""
    errors: list[str] = []
    reader = _load_reader()

    if (root / MARKER_REL).exists():
        errors.append(f"{MARKER_REL} exists: start-up has already written this project's "
                      "settings; the owner deletes the file by hand to run it again")

    settings, bodies = None, None
    proposal = _read_text(root / PROPOSAL_REL)
    if proposal is None:
        errors.append(f"{PROPOSAL_REL} is missing or is not UTF-8")
    else:
        parsed = _parse_proposal(proposal, errors)
        if parsed is not None:
            block, bodies = parsed
            try:
                settings = reader.parse(block.encode("utf-8"), SETTINGS_SHOWN)
            except reader.ProjectSettingsError as e:
                errors.append(str(e))

    if settings is not None:
        try:
            current = reader.load(root / SETTINGS_REL)
        except reader.ProjectSettingsError as e:
            errors.append(str(e))
        else:
            if settings.interpreter != current.interpreter:
                errors.append(
                    f"interpreter {settings.interpreter!r} differs from the project's "
                    f"{current.interpreter!r}; the interpreter is set at install, by committing "
                    ".ai-context/project.json before installing (see Before you "
                    "install in the template's README)"
                )
        if not APPROVER.fullmatch(settings.approver):
            errors.append(f"approver {settings.approver!r} must be words of no space, comma, pipe "
                          "or control character, joined by single spaces")
        errors += _code_dir_errors(root, settings.code_dirs)
        errors += document_overlap_errors(settings.strategist_documents, settings.code_dirs)
        heading = settings.invariants_heading
        if not heading.startswith("## ") or any(ord(c) < 0x20 for c in heading):
            errors.append(f"invariants_heading {heading!r} must start with '## ' and hold no "
                          "control character")

    claude = _read_text(root / CLAUDE_REL)
    if claude is None:
        errors.append(f"{CLAUDE_REL} is missing or is not UTF-8")
    session = _read_text(root / SESSION_REL)
    if session is None:
        errors.append(f"{SESSION_REL} is missing or is not UTF-8")
    elif not any(l.startswith("Written: ") for l in _split(session)):
        errors.append(f"{SESSION_REL} has no line starting 'Written: '")

    headings = {"parameters": PARAMETERS, "protected": PROTECTED,
                "invariants": settings.invariants_heading if settings else None}
    if claude is not None:
        matchers = {"parameters": lambda l: l == PARAMETERS, "protected": lambda l: l == PROTECTED}
        if headings["invariants"] is not None:
            matchers["invariants"] = lambda l: l.startswith(headings["invariants"])
        claude_lines = [_bare(l) for l in _split(claude)]
        for name, matches in matchers.items():
            n = sum(1 for l in claude_lines if matches(l))
            if n > 1:
                errors.append(f"{CLAUDE_REL} has {n} lines matching the {name} heading; "
                              "expected at most one")
        for l in claude_lines:
            hit = [name for name, matches in matchers.items() if matches(l)]
            if len(hit) > 1:
                errors.append(f"{CLAUDE_REL} line {l!r} matches more than one target heading "
                              f"({', '.join(hit)})")

    if errors:
        return errors, []

    new_claude = _new_claude(claude, headings, {
        "parameters": bodies[PARAMETERS],
        "invariants": bodies["## Invariants"],
        "protected": bodies[PROTECTED],
    })
    new_session = _new_session(session, stamp)
    new_settings = json.dumps(
        {k: (list(v) if isinstance(v, tuple) else v)
         for k, v in ((k, getattr(settings, k)) for k in reader._KEYS)},
        indent=2, ensure_ascii=False,
    ) + "\n"
    return [], [
        (SETTINGS_REL, _read_text(root / SETTINGS_REL), new_settings),
        (CLAUDE_REL, claude, new_claude),
        (SESSION_REL, session, new_session),
        (MARKER_REL, None, stamp + " UTC\n"),
    ]


def main(argv: list[str], root: Path = ROOT, now=None) -> int:
    if argv not in ([], ["--approve"]):
        sys.stderr.write(USAGE + "\n")
        return USAGE_EXIT
    root = Path(root)
    moment = (now or (lambda: datetime.now(timezone.utc)))().astimezone(timezone.utc)
    stamp = moment.strftime("%Y-%m-%d %H:%M")

    errors, writes = _decide(root, stamp)
    if errors:
        for e in errors:
            sys.stderr.write(f"write_settings refused: {e}\n")
        return REFUSED

    out = ""
    if argv:
        for rel, _old, new in writes:
            _write(root / rel, new.encode("utf-8"))
            out += f"wrote {rel}\n"
    else:
        for rel, old, new in writes[:-1]:
            out += _diff(rel, old or "", new)
        out += f"would write {MARKER_REL}\n"
    sys.stdout.buffer.write(out.encode("utf-8"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
