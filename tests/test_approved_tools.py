"""The approved-tools list and the harness must agree.

`.ai-context/tools/APPROVED.md` is the only path by which the
architecture-strategist runs code. It is default-deny: a command not on the
list is not approved, and zero rows is a valid state. The list is worth
nothing unless the harness agrees with it, so this module holds both
directions: every row has an identical allow rule in `.claude/settings.json`
`permissions.allow` (C1, C2), and every allow entry that grants a shell tool
(Bash, PowerShell, any case) is verbatim some row's rule (S). It also keeps the
file's name out of every instruction file but six, so
the list is not turned into a document that agents learn to edit.

S is default-deny and judges nothing by shape. The first design blocklisted
interpreters and unscoped rules; a blocklist cannot be default-deny, and the
re-review bypassed it with a quoted interpreter (`Bash("<interpreter>" -c:*)`)
and `Bash(*python*)`, and no blocklist covers `bash -c`, `node -e`, `pip` or
`env`/`uv` wrappers. The list is the
only path. At zero rows that means no shell allow entries at all in tracked
settings; convenience rules belong in `settings.local.json`, which this test
does not see. E3 (`defaultMode` bypassPermissions, any case) is separate
because it makes every allow rule moot.

C2 decides the wildcard form from where the command's first placeholder sits.
Separated (`snap.py snapshot <id>`): the rule
ends in ` *` or `:*`. Glued to a path segment (`summary tasks/<topic>`): the
rule is the unstripped prefix plus a bare `*` (`summary tasks/*`). Measured
2026-10-10, folder trusted: `tasks/*` matches `tasks/<topic>`. Documented
(permissions page), not measured: `:*` equals ` *` and the space is part of
the rule, so `tasks/:*` requires a space after `tasks/` and cannot match. A bare `*` glued to a token stays rejected in the separated
case (`x.py*` is an unbounded glob), and a glued rule cannot be broader than
the command prefix. Tools refuse unknown arguments, which bounds what else the
glued glob matches.

What this does not see: **user and local settings are outside the check.**
A broad allow rule in `~/.claude/settings.json` or
`.claude/settings.local.json` bypasses the list and this test would stay
green. Nothing here should be read as covering it.

Two more limits. H walks only the instruction surface, `.claude/`,
`.ai-context/` and the root `CLAUDE.md` (`NAMING_SCOPE`): `docs/`, code
and tests are outside it by the owner's direction, so a document about the system
may name the list. `tasks/` is outside it too,
so a brief that names the list is not caught there. And a placeholder
mid-command (`x.py <topic> --flag`) cuts the
literal prefix at the first `<`, so the rule allows the command without the
trailing flag. The mitigation is that tools refuse extra arguments.

Where the project's own values come from. The interpreter (B1) and the approver
(A2) are read from `.ai-context/project.json` through the shared reader. The
command column and the allow rules cannot read a variable, so they stay literal
and are held to the settings file: a project that runs Python another way gets a
red test that names each command that disagrees. The script is the word after the
interpreter's own words, so an interpreter of several words (`py -3`) is followed
to its script.

Rows granted by install. The template ships four rows approved, and running install is the
adopter's grant of them (the owner, 2026-11-30 and 2026-12-01), so their last cell is
`granted by install` and not an approver and a date: install runs before start-up writes the
approver. A row with that cell is held to the shipped text, cell for cell, with the project's
interpreter in place of `{interpreter}` (A3); a row with any other last cell is held to A2. So an
agent cannot grant a row by writing the cell, and a shipped row whose text changes needs the
owner like any other. B1, B2, C1 and C2 apply to granted rows as to every other.

The validators are pure functions over text, a dict, a repo root and the project
settings, so synthetic inputs can exercise every clause. The settings are written
by the tests, and this repository's own file is read only by the tests that say
so.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

# The control-character guard's suffixes, plus .json (settings files can
# name the list too). Imported rather than copied so the two cannot drift.
from test_docs_integrity import TEXT_SUFFIXES

REPO_ROOT = Path(__file__).resolve().parent.parent
APPROVED_REL = ".ai-context/tools/APPROVED.md"
SETTINGS_REL = ".claude/settings.json"
NAME = "APPROVED.md"
PROJECT_REL = ".ai-context/project.json"
READER_PATH = REPO_ROOT / ".ai-context" / "tools" / "project-settings" / "project_settings.py"


def _load_reader():
    spec = importlib.util.spec_from_file_location("test_approved_tools_project_settings", READER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


READER = _load_reader()

HEADER_CELLS = ["tool", "command", "allow rule", "reads", "writes", "approved"]
TOOLS_DIR = ".ai-context/tools/"


def tools_prefix(interpreter: str) -> str:
    return f"{interpreter} {TOOLS_DIR}"

SHELL_TOOLS = {"bash", "powershell"}   # this host is Windows
# The only files that may name the list.
NAMING_WHITELIST = {
    ".claude/agents/architecture-strategist.md",
    ".ai-context/README.md",
    ".ai-context/manifest.json",
    ".ai-context/tools/APPROVED.md",
    ".ai-context/tools/template/template.py",
    "tests/test_approved_tools.py",
}
# H scans only what is used as part of development, the
# files the harness or a command loads into an agent. Documents about the system
# (docs/), code and tests are outside, so writing one never breaks a test.
NAMING_SCOPE = (".claude", ".ai-context", "CLAUDE.md")


def _split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [cell.strip() for cell in line.split("|")]


def parse_rows(text: str) -> list[list[str]]:
    """Cells of every table row after the header. Raises if the header is
    missing, so a deleted or reworded header cannot read as 'zero rows'."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if _split_row(line) == HEADER_CELLS:
            break
    else:
        raise ValueError("header row not found: " + " | ".join(HEADER_CELLS))
    rows = []
    for line in lines[i + 1:]:
        if not line.strip().startswith("|"):
            break
        cells = _split_row(line)
        if all(re.fullmatch(r":?-+:?", c) for c in cells):   # the separator
            continue
        rows.append(cells)
    return rows


def _unquote(cell: str) -> str:
    cell = cell.strip()
    if len(cell) >= 2 and cell.startswith("`") and cell.endswith("`"):
        cell = cell[1:-1]
    return cell.strip()


def _bash_inner(rule: str) -> str | None:
    m = re.fullmatch(r"Bash\((.*)\)", rule.strip(), flags=re.DOTALL)
    return m.group(1) if m else None


def _rule_parts(rule: str, glued: bool = False) -> tuple[str, bool] | None:
    """(literal prefix, has wildcard) of a `Bash(...)` rule, or None when the
    entry is not one. The accepted wildcard form follows the placeholder.
    Separated (glued=False): only a trailing
    ':*' or ' *'; a bare trailing '*' is NOT stripped, because glued to a token
    it is an unbounded glob (`x.py*` matches `x.py_evil.py`), so it stays in the
    prefix and C2's equality then fails. Glued (the placeholder follows a
    non-space, as in `tasks/<topic>`): only a bare trailing '*' counts, and
    ':*' and ' *' do not, since by the documented rule `tasks/:*` requires a space after `tasks/`
    (not measured; only `tasks/*` was)."""
    inner = _bash_inner(rule)
    if inner is None:
        return None
    if glued:
        if inner.endswith("*") and not inner.endswith((":*", " *")):
            return inner[:-1], True
        return inner, False
    if inner.endswith(":*") or inner.endswith(" *"):
        return inner[:-2], True
    return inner, False


def _placeholder_glued(command: str) -> bool:
    """True when the first `<` directly follows a non-space (`tasks/<topic>`)."""
    i = command.find("<")
    return i > 0 and not command[i - 1].isspace()


def _command_prefix(command: str) -> str:
    return command.split("<")[0].rstrip()


def _tool_name(entry: str) -> str:
    """Lower-cased tool name of an allow entry: the text before the first '(',
    or the whole entry when there is none."""
    return entry.split("(", 1)[0].strip().lower()


def _inside_tools(root: Path, script: str) -> bool:
    try:
        (root / script).resolve().relative_to((root / ".ai-context" / "tools").resolve())
    except ValueError:
        return False
    return True


def row_errors(rows: list[list[str]], root: Path, project) -> list[str]:
    prefix = tools_prefix(project.interpreter)
    # The script is the word after the interpreter's own words, so `py -3 x.py`
    # is followed to `x.py` and not refused as `-3`.
    at = len(project.interpreter.split())
    errors = []
    for n, cells in enumerate(rows, 1):
        if len(cells) != 6 or not all(cells):
            errors.append(f"row {n}: A1 needs exactly 6 non-empty cells, got {cells!r}")
        if len(cells) != 6:
            continue
        command = _unquote(cells[1])
        approved = cells[5]
        if approved == INSTALL_GRANT:
            if cells not in shipped_rows(project.interpreter):
                errors.append(f"row {n}: A3 a row {INSTALL_GRANT!r} must be one the template ships, got {cells!r}")
        elif not re.fullmatch(re.escape(project.approver) + r", \d{4}-\d{2}-\d{2}", approved):
            errors.append(f"row {n}: A2 approved must be '{project.approver}, YYYY-MM-DD', got {approved!r}")
        tokens = command.split()
        script = tokens[at] if len(tokens) > at else ""
        # Textual prefix AND the resolved script inside the tools directory:
        # `.ai-context/tools/../../src/evil.py` passes the first and not the second.
        if not (command.startswith(prefix) and _inside_tools(root, script)):
            errors.append(f"row {n}: B1 command must start with {prefix!r}, got {command!r}")
        if len(tokens) <= at or not (root / script).is_file():
            missing = script if len(tokens) > at else None
            errors.append(f"row {n}: B2 tool file does not exist: {missing!r}")
    return errors


def settings_errors(rows: list[list[str]], settings: dict) -> list[str]:
    allow = settings.get("permissions", {}).get("allow", [])
    errors = []
    row_rules = set()
    for n, cells in enumerate(rows, 1):
        if len(cells) != 6:
            continue   # row_errors reports the shape
        command = _unquote(cells[1])
        rule = _unquote(cells[2])
        row_rules.add(rule)
        if rule not in allow:
            errors.append(f"row {n}: C1 allow rule {rule!r} is not in permissions.allow")
        # Equality, not "is a prefix of": a rule broader than its command
        # would approve commands the owner never saw.
        prefix, wildcard = _rule_parts(rule, _placeholder_glued(command)) or (None, False)
        if prefix != _command_prefix(command):
            errors.append(
                f"row {n}: C2 rule prefix {prefix!r} differs from "
                f"command prefix {_command_prefix(command)!r}"
            )
        # Wildcard if and only if the command has a placeholder: a wildcard
        # on a fixed command approves arguments the owner never saw, and a missing
        # one makes the placeholder unusable.
        if wildcard != ("<" in command):
            errors.append(
                f"row {n}: C2 wildcard is {wildcard} but the command "
                f"{'has' if '<' in command else 'has no'} placeholder"
            )
    # S: default-deny. Nothing about an entry's shape is judged; a shell entry
    # is allowed only if it is verbatim some row's rule.
    for entry in allow:
        if _tool_name(entry) in SHELL_TOOLS and entry not in row_rules:
            errors.append(f"S shell allow entry {entry!r} is not the allow rule of any row")
    if str(settings.get("permissions", {}).get("defaultMode")).lower() == "bypasspermissions":
        errors.append("E3 permissions.defaultMode is bypassPermissions, which makes allow rules moot")
    return errors


def reference_errors(root: Path) -> list[str]:
    """H: files in NAMING_SCOPE that name the list and are not on the whitelist.
    A whitelisted or scope path that does not exist under root is not an error."""
    suffixes = TEXT_SUFFIXES | {".json"}
    offenders = []
    candidates = []
    for entry in NAMING_SCOPE:
        target = root / entry
        if target.is_dir():
            candidates.extend(target.rglob("*"))
        elif target.is_file():
            candidates.append(target)
    for path in candidates:
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        rel_parts = path.relative_to(root).parts
        rel = "/".join(rel_parts)
        if rel in NAMING_WHITELIST:
            continue
        # Case-insensitive: `approved.md` names the list on a case-insensitive host.
        if NAME.lower() in path.read_text(encoding="utf-8", errors="replace").lower():
            offenders.append(rel)
    return sorted(offenders)


# ---- helpers for the synthetic tests ---------------------------------------

GOOD_COMMAND = "fixture/bin/python .ai-context/tools/snap.py snapshot <topic>"
GOOD_RULE = "Bash(fixture/bin/python .ai-context/tools/snap.py snapshot:*)"

# Written by the tests, not read from this repository. Its interpreter is the one
# the synthetic commands in this module are written with.
FIXTURE_SETTINGS = {
    "code_dirs": ["src"],
    "interpreter": "fixture/bin/python",
    "approver": "Owner",
    "invariants_heading": "## Rules",
    "strategist_documents": ["notes/"],
}
# Invented, so that no real project's settings equal them.
PLANTED_INTERPRETER = "planted/bin/python3"
PLANTED_APPROVER = "Ada L."

# Rows the template ships approved. Running install is the adopter's grant for them (the owner,
# 2026-11-30), so their last cell is INSTALL_GRANT, not an approver and a date: start-up writes the
# approver after install. A row with that cell must equal one of these, cell for cell, with the
# project's interpreter in place of {interpreter}. So an agent cannot grant a row by writing the
# cell, and a shipped row whose text changes needs the owner like any other.
INSTALL_GRANT = "granted by install"
SHIPPED_ROWS = (
    (
        "inventory.py",
        "`{interpreter} .ai-context/tools/start-up/inventory.py`",
        "`Bash({interpreter} .ai-context/tools/start-up/inventory.py)`",
        "the names and sizes of the folders and files under the project's root, and the text of "
        "each `.py` file, except under `.git` and virtual environments at any depth and the "
        "top-level `tasks/` and `.ai-context/`",
        "nothing; it prints a JSON inventory",
        INSTALL_GRANT,
    ),
    (
        "write_settings.py",
        "`{interpreter} .ai-context/tools/start-up/write_settings.py`",
        "`Bash({interpreter} .ai-context/tools/start-up/write_settings.py)`",
        "`tasks/start-up-proposal.md`, `.ai-context/project.json`, "
        "`CLAUDE.md`, `.ai-context/SESSION.md`, whether `.ai-context/started` exists, and the "
        "folders the proposal names in `code_dirs`",
        "nothing; it prints what `--approve` would write. The write form, `--approve`, is not "
        "approved here: the owner runs it",
        INSTALL_GRANT,
    ),
    (
        "run_suite.py",
        "`{interpreter} .ai-context/tools/run-suite/run_suite.py`",
        "`Bash({interpreter} .ai-context/tools/run-suite/run_suite.py)`",
        "what the project's tests read",
        "what the project's tests write, and pytest's caches: `.pytest_cache/`, `__pycache__/` "
        "folders, and pytest's temporary folders under the system temp directory. The template's "
        "own tests write only those caches, nothing tracked",
        INSTALL_GRANT,
    ),
    (
        "cost_summary.py",
        "`{interpreter} .ai-context/tools/cost-summary/cost_summary.py summary tasks/<topic>`",
        "`Bash({interpreter} .ai-context/tools/cost-summary/cost_summary.py summary tasks/*)`",
        "`tasks/<topic>/_ai_session_id.log`; for each session in it, "
        "`~/.claude/projects/*/<sid>.jsonl` and `~/.claude/projects/*/<sid>/subagents/`; "
        "`rates.json`",
        "`tasks/<topic>/cost-summary.md`, replaced on each run; nothing else",
        INSTALL_GRANT,
    ),
)


def shipped_rows(interpreter: str) -> list[list[str]]:
    return [[cell.replace("{interpreter}", interpreter) for cell in row] for row in SHIPPED_ROWS]


def _project(tmp_path: Path, **changes):
    path = tmp_path / "project.json"
    path.write_text(json.dumps({**FIXTURE_SETTINGS, **changes}), encoding="utf-8")
    return READER.load(path)


def _row(tool="snap", command=GOOD_COMMAND, rule=GOOD_RULE, reads="tasks/",
         writes="tasks/x", approved="Owner, 2026-10-08") -> str:
    def q(s):
        return f"`{s}`" if s else s
    return "| " + " | ".join([tool, q(command), q(rule), reads, writes, approved]) + " |"


def _table(*rows: str) -> str:
    head = "| " + " | ".join(HEADER_CELLS) + " |\n|:--|:--|:--|:--|:--|:--|\n"
    return "Preamble text.\n\n" + head + "".join(r + "\n" for r in rows)


def _root_with_tool(tmp_path: Path, rel: str = ".ai-context/tools/snap.py") -> Path:
    (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / rel).write_text("# tool\n", encoding="utf-8")
    return tmp_path


def _settings(*allow: str) -> dict:
    return {"permissions": {"allow": list(allow)}}


# ---- tests -----------------------------------------------------------------

def test_real_approved_list_and_settings_are_consistent():
    """Breaks if this fails: the harness permits something the list does not
    record, or the list records something the harness does not permit - the
    list stops being the complete statement of what the architecture-strategist
    may run. Also fails if the table header is removed (parse_rows raises), or
    if a row's command or approval disagrees with the interpreter or approver in
    the project settings. Reads this repository's own settings deliberately."""
    rows = parse_rows((REPO_ROOT / APPROVED_REL).read_text(encoding="utf-8"))
    settings = json.loads((REPO_ROOT / SETTINGS_REL).read_text(encoding="utf-8"))
    project = READER.load(REPO_ROOT / PROJECT_REL)
    assert row_errors(rows, REPO_ROOT, project) + settings_errors(rows, settings) == []


def test_row_with_empty_cell_is_rejected(tmp_path):
    """A1. Breaks if this fails: a row with a blank 'writes' or 'reads' cell is
    accepted, so approval no longer states what the command touches."""
    root = _root_with_tool(tmp_path)
    rows = parse_rows(_table(_row(reads="")))
    assert len(rows[0]) == 6   # the blank cell is kept, not dropped
    assert row_errors(rows, root, _project(tmp_path)) == [
        f"row 1: A1 needs exactly 6 non-empty cells, got {rows[0]!r}"
    ]


def test_row_without_the_approver_and_date_is_rejected(tmp_path):
    """A2. Breaks if this fails: a row without the approver's name and a date is
    accepted, so a row an agent wrote reads as an approval."""
    root = _root_with_tool(tmp_path)
    rows = parse_rows(_table(_row(approved="Owner")))
    assert row_errors(rows, root, _project(tmp_path)) == [
        "row 1: A2 approved must be 'Owner, YYYY-MM-DD', got 'Owner'"
    ]


def test_an_approval_with_text_after_the_date_is_rejected(tmp_path):
    """A2 (whole cell). Breaks if this fails: the approval is matched at its start only, so a
    cell that adds words after the date, such as a condition, reads as a plain approval."""
    root = _root_with_tool(tmp_path)
    rows = parse_rows(_table(_row(approved="Owner, 2026-10-08 if green")))
    assert row_errors(rows, root, _project(tmp_path)) == [
        "row 1: A2 approved must be 'Owner, YYYY-MM-DD', got 'Owner, 2026-10-08 if green'"
    ]


def test_command_outside_tools_dir_is_rejected(tmp_path):
    """B1. Breaks if this fails: a row can approve a command that is not a
    tool under .ai-context/tools/, such as any script in src/. The file exists
    here so that only B1 can be responsible."""
    root = _root_with_tool(tmp_path, "src/x.py")
    command = "fixture/bin/python src/x.py"
    rows = parse_rows(_table(_row(command=command)))
    prefix = tools_prefix(FIXTURE_SETTINGS["interpreter"])
    assert row_errors(rows, root, _project(tmp_path)) == [
        f"row 1: B1 command must start with {prefix!r}, got {command!r}"
    ]


def test_command_escaping_tools_dir_by_traversal_is_rejected(tmp_path):
    """B1 (traversal). Breaks if this fails: a command that starts with the
    tools prefix textually but resolves to src/evil.py is accepted, so a row
    can approve any script in the repo. The target exists so only B1 fires."""
    (tmp_path / ".ai-context" / "tools").mkdir(parents=True)
    root = _root_with_tool(tmp_path, "src/evil.py")
    command = "fixture/bin/python .ai-context/tools/../../src/evil.py"
    rows = parse_rows(_table(_row(command=command)))
    prefix = tools_prefix(FIXTURE_SETTINGS["interpreter"])
    assert row_errors(rows, root, _project(tmp_path)) == [
        f"row 1: B1 command must start with {prefix!r}, got {command!r}"
    ]


def test_command_for_missing_tool_file_is_rejected(tmp_path):
    """B2. Breaks if this fails: a row approves a tool that is not there, so
    the file can later be created by anyone and inherit the owner's approval."""
    rows = parse_rows(_table(_row()))   # tmp_path holds no tool file
    assert row_errors(rows, tmp_path, _project(tmp_path)) == [
        "row 1: B2 tool file does not exist: '.ai-context/tools/snap.py'"
    ]


def test_the_settings_interpreter_decides_which_commands_pass(tmp_path):
    """B1 (settings). Breaks if this fails: B1 holds commands to an interpreter
    written in the test, accepts this repository's interpreter beside the
    project's, or checks only the first row, so a project that starts Python
    another way gets a green list over commands its harness cannot run. Refused
    and accepted rows alternate so each of those fails with a different value. Reads this
    repository's interpreter deliberately, so that it is not written here."""
    this_repository = READER.load(REPO_ROOT / PROJECT_REL).interpreter
    assert this_repository != PLANTED_INTERPRETER
    root = _root_with_tool(tmp_path)
    _root_with_tool(tmp_path, ".ai-context/tools/run.py")
    project = _project(tmp_path, interpreter=PLANTED_INTERPRETER)
    commands = [
        GOOD_COMMAND,
        "planted/bin/python3 .ai-context/tools/snap.py snapshot <topic>",
        f"{this_repository} .ai-context/tools/run.py",
        "planted/bin/python3 .ai-context/tools/run.py",
    ]
    rows = parse_rows(_table(*(_row(command=c) for c in commands)))
    # The planted interpreter is one word, so the script is each command's second word. When this
    # repository's interpreter has several words (`py -3`), row 3's second word is one of them and
    # not a file, so B2 names it as well; for one word, the slice is empty.
    row_3_b2 = [
        f"row 3: B2 tool file does not exist: {word!r}" for word in this_repository.split()[1:2]
    ]
    assert row_errors(rows, root, project) == [
        "row 1: B1 command must start with 'planted/bin/python3 .ai-context/tools/', "
        f"got {commands[0]!r}",
        "row 3: B1 command must start with 'planted/bin/python3 .ai-context/tools/', "
        f"got {commands[2]!r}",
        *row_3_b2,
    ]


def test_an_interpreter_of_several_words_is_followed_to_its_script(tmp_path):
    """B1 and B2 (several words). Breaks if this fails: the script is read as the
    second word of the command, so a project whose interpreter is `py -3` has every
    row refused as outside the tools folder and its tool reported missing as
    '-3', although the row is exactly right."""
    root = _root_with_tool(tmp_path)
    rows = parse_rows(_table(_row(command="py -3 .ai-context/tools/snap.py snapshot <topic>")))
    assert row_errors(rows, root, _project(tmp_path, interpreter="py -3")) == []


def test_a_missing_tool_under_an_interpreter_of_several_words_is_named_by_its_script(tmp_path):
    """B2 (several words). Breaks if this fails: the missing tool is named by the command's second
    word, so under `py -3` the report names '-3' and not the script that is missing."""
    rows = parse_rows(_table(_row(command="py -3 .ai-context/tools/snap.py snapshot <topic>")))
    assert row_errors(rows, tmp_path, _project(tmp_path, interpreter="py -3")) == [
        "row 1: B2 tool file does not exist: '.ai-context/tools/snap.py'"
    ]


def test_a_command_that_is_only_the_interpreter_names_no_tool(tmp_path):
    """B2 (no script). Breaks if this fails: a command holding only the interpreter's own words
    is reported with a tool name it does not have, an empty one or one of those words."""
    rows = parse_rows(_table(_row(command="py -3")))
    assert row_errors(rows, tmp_path, _project(tmp_path, interpreter="py -3")) == [
        "row 1: B1 command must start with 'py -3 .ai-context/tools/', got 'py -3'",
        "row 1: B2 tool file does not exist: None",
    ]


def test_the_approver_token_decides_which_approvals_pass(tmp_path):
    """A2 (settings). Breaks if this fails: A2 holds approvals to a name written in
    the test, accepts any name, accepts this repository's approver beside the
    project's, leaves a dot in the token unescaped, or checks only the first row,
    so a project with another owner can never pass, or a row anyone wrote passes.
    Reads this repository's approver deliberately, so that its name is not written
    here; the planted token must accept its own dates and refuse this one's. The planted token is
    this repository's approver followed by `PLANTED_APPROVER`, so it differs from it in every
    project by construction, and no approver name can make this test fail unmutated."""
    this_repository = READER.load(REPO_ROOT / PROJECT_REL).approver
    planted = f"{this_repository} {PLANTED_APPROVER}"
    root = _root_with_tool(tmp_path)
    project = _project(tmp_path, approver=planted)
    approvals = [
        f"{this_repository}, 2026-10-08",
        f"{planted}, 2026-10-08",
        "Grace, 2026-10-08",
        f"{planted}, 2026-11-05",
        f"{planted[:-1]}x, 2026-10-08",
    ]
    rows = parse_rows(_table(*(_row(approved=a) for a in approvals)))
    assert row_errors(rows, root, project) == [
        f"row 1: A2 approved must be '{planted}, YYYY-MM-DD', got {approvals[0]!r}",
        f"row 3: A2 approved must be '{planted}, YYYY-MM-DD', got {approvals[2]!r}",
        f"row 5: A2 approved must be '{planted}, YYYY-MM-DD', got {approvals[4]!r}",
    ]


SHIPPED_TOOLS = (
    ".ai-context/tools/start-up/inventory.py",
    ".ai-context/tools/start-up/write_settings.py",
    ".ai-context/tools/run-suite/run_suite.py",
    ".ai-context/tools/cost-summary/cost_summary.py",
)


def _root_with_shipped_tools(tmp_path: Path) -> Path:
    for rel in SHIPPED_TOOLS:
        _root_with_tool(tmp_path, rel)
    return tmp_path


def _line(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def test_the_shipped_rows_pass_as_granted_by_install(tmp_path):
    """A3 (accept). Breaks if this fails: a row the template ships, with the project's interpreter
    and the grant in its last cell, is refused, or is held to A2 as well, so every fresh install's
    suite is red; or a shipped rule fails C1 or C2 beside its own row."""
    root = _root_with_shipped_tools(tmp_path)
    shipped = shipped_rows(FIXTURE_SETTINGS["interpreter"])
    rows = parse_rows(_table(*(_line(cells) for cells in shipped)))
    assert len(rows) == len(SHIPPED_ROWS) == 4
    assert row_errors(rows, root, _project(tmp_path)) == []
    assert settings_errors(rows, _settings(*(_unquote(cells[2]) for cells in shipped))) == []


def _changed_cell(index: int) -> list[str]:
    """The writer's shipped row with one cell changed: the command and the rule gain the write
    form, which is exactly what the grant must not cover; any other cell gains words."""
    cells = shipped_rows(FIXTURE_SETTINGS["interpreter"])[1]
    if index in (1, 2):
        cells[index] = cells[index].replace("write_settings.py", "write_settings.py --approve")
    else:
        cells[index] = cells[index] + " and more"
    return cells


@pytest.mark.parametrize("index", [0, 1, 2, 3, 4], ids=["tool", "command", "rule", "reads", "writes"])
def test_a_granted_row_must_be_the_shipped_text(tmp_path, index):
    """A3 (pin). Breaks if this fails: a row whose last cell is the grant is accepted with any cell
    differing from the text the template ships, so an agent grants a command, or widens one, by
    writing the cell. One cell at a time, so that a check of some cells only fails here."""
    root = _root_with_shipped_tools(tmp_path)
    cells = _changed_cell(index)
    rows = parse_rows(_table(_line(cells)))
    assert row_errors(rows, root, _project(tmp_path)) == [
        f"row 1: A3 a row {INSTALL_GRANT!r} must be one the template ships, got {rows[0]!r}"
    ]


def test_a_shipped_row_is_matched_with_the_projects_interpreter(tmp_path):
    """A3 (interpreter). Breaks if this fails: the shipped text is compared with `{interpreter}`
    unfilled, or filled with an interpreter other than the project's, so a granted row passes
    only in a project whose interpreter happens to match; or a granted row escapes B1. The second
    row carries another interpreter, so it is refused by A3 and by B1."""
    root = _root_with_shipped_tools(tmp_path)
    project = _project(tmp_path, interpreter=PLANTED_INTERPRETER)
    planted = shipped_rows(PLANTED_INTERPRETER)[0]
    other = shipped_rows(FIXTURE_SETTINGS["interpreter"])[0]
    rows = parse_rows(_table(_line(planted), _line(other)))
    assert row_errors(rows, root, project) == [
        f"row 2: A3 a row {INSTALL_GRANT!r} must be one the template ships, got {rows[1]!r}",
        f"row 2: B1 command must start with {tools_prefix(PLANTED_INTERPRETER)!r}, "
        f"got {_unquote(rows[1][1])!r}",
    ]


def test_a_granted_row_still_needs_its_tool_file(tmp_path):
    """B2 (granted). Breaks if this fails: a granted row is exempt from B2, so the grant covers a
    tool that is not there and passes to whatever file is later put at its path."""
    rows = parse_rows(_table(_line(shipped_rows(FIXTURE_SETTINGS["interpreter"])[0])))
    assert row_errors(rows, tmp_path, _project(tmp_path)) == [
        "row 1: B2 tool file does not exist: '.ai-context/tools/start-up/inventory.py'"
    ]


def test_the_grant_is_the_whole_cell(tmp_path):
    """A3 (token). Breaks if this fails: a last cell that starts with the grant and adds a date is
    read as the grant, so the cell's form decides nothing; it is an approval, held to A2. The
    bare grant beside it, with the shipped text, passes."""
    root = _root_with_shipped_tools(tmp_path)
    shipped = shipped_rows(FIXTURE_SETTINGS["interpreter"])[0]
    dated = shipped[:5] + [f"{INSTALL_GRANT}, 2026-11-30"]
    rows = parse_rows(_table(_line(shipped), _line(dated)))
    assert row_errors(rows, root, _project(tmp_path)) == [
        f"row 2: A2 approved must be 'Owner, YYYY-MM-DD', got '{INSTALL_GRANT}, 2026-11-30'"
    ]


def test_row_without_its_allow_rule_is_rejected():
    """C1. Breaks if this fails: a row the owner approved is not actually permitted
    by the harness, or the harness permits it under different text than the
    list records."""
    rows = parse_rows(_table(_row()))
    assert settings_errors(rows, _settings()) == [
        f"row 1: C1 allow rule {GOOD_RULE!r} is not in permissions.allow"
    ]


def test_allow_rule_broader_than_its_command_is_rejected():
    """C2. Breaks if this fails: a rule that is merely a prefix of the command
    (here, the whole tools directory) is accepted, and the harness then permits
    every tool in the directory when the owner approved one command. Equality, not
    one-directional prefix."""
    broad = "Bash(fixture/bin/python .ai-context/tools/:*)"
    rows = parse_rows(_table(_row(rule=broad)))
    assert settings_errors(rows, _settings(broad)) == [
        "row 1: C2 rule prefix 'fixture/bin/python .ai-context/tools/' "
        "differs from command prefix "
        "'fixture/bin/python .ai-context/tools/snap.py snapshot'"
    ]
    # And the matching rule, in either wildcard form, is accepted.
    star_ok = "Bash(fixture/bin/python .ai-context/tools/snap.py snapshot *)"
    for ok in (GOOD_RULE, star_ok):
        rows = parse_rows(_table(_row(rule=ok)))
        assert settings_errors(rows, _settings(ok)) == []


def test_bare_star_wildcard_is_not_a_wildcard():
    """C2 (bare '*'). Breaks if this fails: `x.py*` is treated like `x.py *`,
    but glued to the token it is an unbounded glob that also matches
    `x.py_evil.py` and `snapshot-delete`. Both the prefix and the wildcard
    clause report it."""
    for rule_text, prefix in (
        ("snap.py snapshot*", "snap.py snapshot*"),
        ("snap.py*", "snap.py*"),
    ):
        rule = f"Bash(fixture/bin/python .ai-context/tools/{rule_text})"
        rows = parse_rows(_table(_row(rule=rule)))
        assert settings_errors(rows, _settings(rule)) == [
            f"row 1: C2 rule prefix 'fixture/bin/python .ai-context/tools/{prefix}' "
            "differs from command prefix "
            "'fixture/bin/python .ai-context/tools/snap.py snapshot'",
            "row 1: C2 wildcard is False but the command has placeholder",
        ]


GLUED_COMMAND = "fixture/bin/python .ai-context/tools/snap.py summary tasks/<topic>"
GLUED_PREFIX = "fixture/bin/python .ai-context/tools/snap.py summary tasks/"
GLUED_ERR = (
    "row 1: C2 rule prefix {p!r} differs from command prefix " + repr(GLUED_PREFIX)
)


def _glued_errors(rule_tail: str) -> list[str]:
    rule = f"Bash({rule_tail})"
    rows = parse_rows(_table(_row(command=GLUED_COMMAND, rule=rule)))
    return settings_errors(rows, _settings(rule))


def test_glued_placeholder_with_bare_star_rule_is_accepted():
    """C2 (glued, accept). Breaks if this fails: the form measured to match
    (`summary tasks/*` for `summary tasks/<topic>`) is rejected, so the real
    cost-summary row can never pass and the suite stays red."""
    assert _glued_errors(GLUED_PREFIX + "*") == []


def test_glued_placeholder_with_colon_star_rule_is_rejected():
    """C2 (glued, ':*'). Breaks if this fails: `tasks/:*` is accepted. By
    the documented rule it equals `tasks/ *` (not measured), which cannot match
    `tasks/<topic>`, so the row
    would read as approved while the harness prompts or refuses every call."""
    assert _glued_errors(GLUED_PREFIX + ":*") == [
        GLUED_ERR.format(p=GLUED_PREFIX + ":*"),
        "row 1: C2 wildcard is False but the command has placeholder",
    ]


def test_glued_placeholder_with_space_star_rule_is_rejected():
    """C2 (glued, ' *'). Breaks if this fails: `tasks/ *` is accepted, but it
    requires a space after `tasks/` and so does not match `tasks/<topic>`."""
    assert _glued_errors(GLUED_PREFIX + " *") == [
        GLUED_ERR.format(p=GLUED_PREFIX + " *"),
        "row 1: C2 wildcard is False but the command has placeholder",
    ]


@pytest.mark.parametrize("tail", [
    "fixture/bin/python .ai-context/tools/snap.py summary *",
    "fixture/bin/python .ai-context/tools/snap.py summary t*",
    "fixture/bin/python .ai-context/tools/snap.py summary tasks*",
])
def test_glued_bare_star_rule_broader_than_command_prefix_is_rejected(tail):
    """C2 (glued, breadth). Breaks if this fails: a bare `*` rule whose prefix
    is shorter than the command's (`summary *`, `summary t*`) is accepted, and
    the harness then permits arguments outside `tasks/` that the owner never saw."""
    errors = _glued_errors(tail)
    assert errors and errors[0].startswith("row 1: C2 rule prefix ")


def test_wildcard_on_command_without_placeholder_is_rejected():
    """C2 (wildcard iff placeholder). Breaks if this fails: a fixed command
    gets a wildcard rule, so the harness allows any arguments after the
    command although the owner approved it with none."""
    command = "fixture/bin/python .ai-context/tools/snap.py summary"
    rule = "Bash(fixture/bin/python .ai-context/tools/snap.py summary:*)"
    rows = parse_rows(_table(_row(command=command, rule=rule)))
    assert settings_errors(rows, _settings(rule)) == [
        "row 1: C2 wildcard is True but the command has no placeholder"
    ]
    exact = "Bash(fixture/bin/python .ai-context/tools/snap.py summary)"
    rows = parse_rows(_table(_row(command=command, rule=exact)))
    assert settings_errors(rows, _settings(exact)) == []


@pytest.mark.parametrize("entry", [
    '''Bash("fixture/bin/python" -c:*)''',   # quoted interpreter: bypassed the old blocklist
    "Bash(*python*)",                              # embedded glob: bypassed it too
    "Bash(* -c *)",
    "Bash(bash -c:*)",
    "Bash(node -e:*)",
    "Bash",
    "Bash(:*)",
    "Bash(git status)",                            # harmless, but not on the list
    "Bash(./.ai-context/tools/run.sh:*)",
    "bash(python:*)",                              # tool name in lower case
    "PowerShell(python -c *)",
])
def test_shell_allow_entry_without_a_row_is_rejected(entry):
    """S. Breaks if this fails: the harness permits a shell command that is
    not some row's rule verbatim, so the list is no longer the only path by
    which the architecture-strategist runs code. Judged by absence from the
    list, never by the entry's shape, so a spelling nobody anticipated is
    denied as well."""
    assert settings_errors([], _settings(entry)) == [
        f"S shell allow entry {entry!r} is not the allow rule of any row"
    ]


def test_shell_allow_entry_that_is_a_rows_rule_is_accepted():
    """S (exemption). Breaks if this fails: a row's own rule is reported as
    an error, so no approved command could ever be permitted."""
    rows = parse_rows(_table(_row()))
    assert settings_errors(rows, _settings(GOOD_RULE)) == []


@pytest.mark.parametrize("entry", ["Read(./docs/**)", "WebFetch", "Edit(*)"])
def test_non_shell_allow_entry_is_out_of_scope(entry):
    """S (scope). Breaks if this fails: S starts judging tools it does not
    govern, and every Read or Edit convenience rule turns the suite red."""
    assert settings_errors([], _settings(entry)) == []


@pytest.mark.parametrize("mode", ["bypassPermissions", "BypassPermissions"])
def test_bypass_permissions_default_mode_is_rejected(mode):
    """E3. Breaks if this fails: defaultMode bypassPermissions, in any case, is
    accepted, and the harness stops asking about anything, so no allow rule or
    list row constrains what the architecture-strategist runs."""
    settings = {"permissions": {"allow": [], "defaultMode": mode}}
    assert settings_errors([], settings) == [
        "E3 permissions.defaultMode is bypassPermissions, which makes allow rules moot"
    ]


def test_ordinary_default_mode_is_accepted():
    """E3 (negative). Breaks if this fails: E3 fires on every defaultMode, or on
    a settings file with none."""
    assert settings_errors([], {"permissions": {"defaultMode": "default"}}) == []
    assert settings_errors([], {}) == []


def test_approved_list_is_named_only_by_whitelisted_files():
    """H. Breaks if this fails: an instruction file (.claude/, .ai-context/,
    CLAUDE.md) outside the six places names the list, so agents learn of it
    from briefs and prompts and the path to editing it widens. docs/, code and
    tests are outside the scope by the owner's direction. Widening the
    whitelist is the owner's call, not a test edit."""
    assert reference_errors(REPO_ROOT) == []


def test_every_naming_scope_entry_exists():
    """H (scope). Breaks if this fails: a scope entry was renamed or moved, so the
    walk scans nothing there and H passes vacuously while agents' instruction
    files name the list."""
    missing = [e for e in NAMING_SCOPE if not (REPO_ROOT / e).exists()]
    assert missing == []


def test_reference_check_is_case_insensitive_and_respects_the_whitelist(tmp_path):
    """H (synthetic). Breaks if this fails: a lowercase or mixed-case mention in
    the instruction surface escapes H on a case-insensitive host; a .json under
    .claude/ is missed; a file outside the scope (docs/, code, config, tasks/)
    is wrongly reported; or a whitelisted file inside the scope is.
    Fixes the walk on a tmp_path root, which the real-tree test cannot show."""
    files = {
        ".claude/agents/a.md": "see approved.md",
        ".ai-context/prompts/b.md": "see Approved.MD here",
        "CLAUDE.md": "the list is APPROVED.md",
        ".claude/settings.json": '{"x": "APPROVED.md"}',
        ".claude/clean.md": "nothing to see",
        "docs/d.md": "APPROVED.md",                     # outside the scope
        "src/code.py": "# APPROVED.md",                 # outside the scope
        "cfg/c.json": '{"x": "APPROVED.md"}',           # outside the scope
        "tasks/skipped.md": "APPROVED.md",              # outside the walk
        ".ai-context/README.md": "APPROVED.md",         # whitelisted, in scope
    }
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    assert reference_errors(tmp_path) == [
        ".ai-context/prompts/b.md",
        ".claude/agents/a.md",
        ".claude/settings.json",
        "CLAUDE.md",
    ]
