"""The template repository's own README must agree with the files it describes.

What breaks if this fails: the README links to a file or a section that is gone, cites a path that
does not exist, lists a command with no command file or leaves a command file unlisted, names a
tool script that is not there, or spells the project name any way but `contraccord`. The suite
stayed green through all of these before this file existed. Each failure line names the README
line, the token and the rule.

This file checks the template repository's own README.md. It is not one of the files install
copies into a project: an adopter's README has no command table and does not carry the template's
name, so the check would fail there on its first run.

The rules, applied in this order by `check`:

* Links: `[text](target)` outside code fences. A target holding a colon is external and is
  reported, not followed. A target starting with a hash must equal the slug of exactly one heading.
  A target holding a hash anywhere else is a section of another file and is reported. Any other
  target must exist as a file or a directory.
* Citations: a backticked span with no whitespace that starts with one of the four development
  roots must exist. There is no exemption for a span holding a placeholder or a wildcard: a case
  not covered is an error that names it.
* The command table (a table whose header starts with Command): each row is a linked command whose
  link is its own command file, and the rows match the command files one to one.
* The tools table (a table whose header starts with Tool): each row links a script under the tools
  folder, and the table has rows. One direction only: a script with no row is not reported.
* The name: every spelling of it, in any case, in the whole file, must be exactly `contraccord`,
  and the first line must be the title with that name.

Every rule is shown able to fail by a fixture tree built under tmp_path; the live test shows the
README passes. Nothing reads the clone from a fixture.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent

LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")
SPAN = re.compile(r"`([^`\n]+)`")
CMD_CELL = re.compile(r"\[`/([\w-]+)`\]\(([^)]+)\)")
TOOL_CELL = re.compile(r"\[[^\]]+\]\(\.ai-context/tools/[^)]+\.py\)")
NAME = re.compile(r"contr[a\s_-]*c+ord", re.IGNORECASE)
ROOTS = (".ai-context/", ".claude/", "docs/", "tests/")
TITLE = "# `contraccord`"


def _slug(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def _tables(lines: list[str], fenced: set[int], first_cell: str):
    """Yield (line number, cells) for each row of every table whose header starts with
    `first_cell`; the separator row is skipped and the table ends at the first line not starting
    with a pipe."""
    i = 0
    while i < len(lines):
        n = i + 1
        if n not in fenced and lines[i].startswith("|"):
            if _cells(lines[i])[0] == first_cell:
                j = i + 2
                while j < len(lines) and lines[j].startswith("|"):
                    yield j + 1, _cells(lines[j])
                    j += 1
                i = j
                continue
        i += 1


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.split("|")[1:-1]] or [""]


def check(root: Path) -> list[str]:
    text = (root / "README.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    fenced: set[int] = set()
    inside = False
    for n, line in enumerate(lines, 1):
        if line.startswith("```"):
            inside = not inside
            fenced.add(n)
        elif inside:
            fenced.add(n)
    out: list[str] = []

    slugs: list[str] = []
    for n, line in enumerate(lines, 1):
        m = re.match(r"#+ (.*)", line)
        if n not in fenced and m:
            slugs.append(_slug(m.group(1)))

    for n, line in enumerate(lines, 1):
        if n in fenced:
            continue
        for m in LINK.finditer(line):
            target = m.group(1)
            if ":" in target:
                out.append(f"README.md:{n}: link {target} - external, not checked")
            elif target.startswith("#"):
                k = slugs.count(target[1:])
                if k != 1:
                    out.append(f"README.md:{n}: anchor {target} - {k} headings, not one")
            elif "#" in target:
                out.append(f"README.md:{n}: link {target} - a section of another file, not checked")
            elif not (root / target).exists():
                out.append(f"README.md:{n}: link {target} - no such file or directory")

    for n, line in enumerate(lines, 1):
        if n in fenced:
            continue
        for m in SPAN.finditer(line):
            token = m.group(1)
            if not re.search(r"\s", token) and token.startswith(ROOTS):
                if not (root / token).exists():
                    out.append(f"README.md:{n}: citation {token} - no such file or directory")

    names: list[str] = []
    for n, cells in _tables(lines, fenced, "Command"):
        m = CMD_CELL.fullmatch(cells[0])
        if not m:
            out.append(f"README.md:{n}: command row {cells[0]} - not a linked command")
            continue
        names.append(m.group(1))
        if m.group(2) != f".claude/commands/{m.group(1)}.md":
            out.append(f"README.md:{n}: command row /{m.group(1)} links {m.group(2)}")
    stems = sorted(p.stem for p in (root / ".claude" / "commands").glob("*.md"))
    for stem in stems:
        if stem not in names:
            out.append(f"README.md: command /{stem} has a file and no row")
    for name in dict.fromkeys(names):
        if name not in stems:
            out.append(f"README.md: command /{name} has a row and no file")
    for name in dict.fromkeys(names):
        if names.count(name) > 1:
            out.append(f"README.md: command /{name} has {names.count(name)} rows")

    rows = 0
    for n, cells in _tables(lines, fenced, "Tool"):
        rows += 1
        if not TOOL_CELL.fullmatch(cells[0]):
            out.append(
                f"README.md:{n}: tools row {cells[0]} - names no script under .ai-context/tools/"
            )
    if rows == 0:
        out.append("README.md: the tools table has no rows")

    for m in NAME.finditer(text):
        if m.group(0) != "contraccord":
            n = text.count("\n", 0, m.start()) + 1
            out.append(f"README.md:{n}: name '{m.group(0)}' - not 'contraccord'")
    if (lines[0] if lines else "") != TITLE:
        out.append(f"README.md:1: title is not {TITLE}")

    return out


CLEAN = """# `contraccord`

See [overview](#overview), [the guide](docs/guide.md) and [the licence](LICENSE).

## Overview

It cites `.ai-context/notes.md` and `tests/test_x.py`.

| Command | What it does |
|:--|:--|
| [`/alpha`](.claude/commands/alpha.md) | first |

| Tool | What it does |
|:--|:--|
| [t.py](.ai-context/tools/t/t.py) | first |
"""

FILES = (
    "docs/guide.md", "LICENSE", ".ai-context/notes.md", "tests/test_x.py",
    ".claude/commands/alpha.md", ".ai-context/tools/t/t.py",
)


def _tree(tmp_path: Path, readme: str = CLEAN, extra: tuple[str, ...] = ()) -> Path:
    for rel in FILES + extra:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(readme, encoding="utf-8")
    return tmp_path


def _edit(old: str, new: str) -> str:
    assert old in CLEAN, old
    return CLEAN.replace(old, new, 1)


def test_the_readme_resolves():
    """Breaks if the template's README has a broken link, citation, command row, tools row or
    spelling of the name: the defects that passed the whole suite at the last milestone's close."""
    assert check(REPO) == []


def test_a_clean_tree_passes(tmp_path):
    """Breaks if the checker reports a defect in a README that has none: every fixture below would
    then fail for the wrong reason and the rules could not be told apart."""
    assert check(_tree(tmp_path)) == []


def test_l1_a_missing_path_is_reported(tmp_path):
    """Breaks if a link to a file that is gone goes unseen."""
    root = _tree(tmp_path, _edit("(docs/guide.md)", "(docs/missing.md)"))
    assert check(root) == ["README.md:3: link docs/missing.md - no such file or directory"]


def test_l2_an_anchor_with_no_heading_is_reported(tmp_path):
    """Breaks if an in-page link to a heading that does not exist goes unseen."""
    root = _tree(tmp_path, _edit("(#overview)", "(#nowhere)"))
    assert check(root) == ["README.md:3: anchor #nowhere - 0 headings, not one"]


def test_l3_an_anchor_with_two_headings_is_reported(tmp_path):
    """Breaks if an in-page link that two headings answer to goes unseen: it resolves to the
    wrong one when the first is renamed."""
    root = _tree(tmp_path, CLEAN + "\n## Overview\n")
    assert check(root) == ["README.md:3: anchor #overview - 2 headings, not one"]


def test_l4_an_external_link_is_named(tmp_path):
    """Breaks if an external link is silently passed, or reported as a missing file, instead of
    named as not checked."""
    root = _tree(tmp_path, _edit("(LICENSE)", "(https://example.com/x)"))
    assert check(root) == ["README.md:3: link https://example.com/x - external, not checked"]


def test_l5_a_link_into_another_files_section_is_named(tmp_path):
    """Breaks if a path-and-fragment link is silently passed, or reported as a missing file,
    instead of named as not checked."""
    root = _tree(tmp_path, _edit("(docs/guide.md)", "(docs/guide.md#part)"))
    assert check(root) == [
        "README.md:3: link docs/guide.md#part - a section of another file, not checked"
    ]


@pytest.mark.parametrize("prefix", (".ai-context/", ".claude/", "docs/", "tests/"))
def test_c1_a_citation_under_each_root_must_exist(tmp_path, prefix):
    """Breaks if a backticked path under this root is no longer checked, so a rename leaves the
    README citing nothing."""
    root = _tree(tmp_path, _edit("`tests/test_x.py`", f"`{prefix}absent.txt`"))
    assert check(root) == [f"README.md:7: citation {prefix}absent.txt - no such file or directory"]


def test_a_code_fence_is_skipped_by_every_rule_but_the_name(tmp_path):
    """Breaks if anything inside a code fence is read as README structure: a fenced broken link,
    citation, heading (which would make an anchor outside the fence ambiguous) or table row is an
    example, not a claim. The name rule is the exception, so the one fenced misspelling must still
    be reported, on its own line."""
    fence = (
        "\n```\n"
        "[x](docs/nope.md)\n"
        "`docs/nope.md`\n"
        "## Overview\n"
        "| Command | What |\n"
        "|:--|:--|\n"
        "| nope | x |\n"
        "Contraccord\n"
        "```\n"
    )
    root = _tree(tmp_path, CLEAN + fence)
    assert check(root) == ["README.md:24: name 'Contraccord' - not 'contraccord'"]


def test_k1_a_command_file_with_no_row_is_reported(tmp_path):
    """Breaks if a command file the README never lists goes unseen."""
    root = _tree(tmp_path, extra=(".claude/commands/beta.md",))
    assert check(root) == ["README.md: command /beta has a file and no row"]


def test_k2_a_command_row_with_no_file_is_reported(tmp_path):
    """Breaks if a listed command with no file behind it is reported only as a broken link, or
    not at all: the row's link breaks too, so both lines are expected."""
    row = "| [`/ghost`](.claude/commands/ghost.md) | x |\n"
    root = _tree(tmp_path, _edit("| first |\n\n| Tool", "| first |\n" + row + "\n| Tool"))
    assert check(root) == [
        "README.md:12: link .claude/commands/ghost.md - no such file or directory",
        "README.md: command /ghost has a row and no file",
    ]


def test_k3_a_command_with_two_rows_is_reported(tmp_path):
    """Breaks if a command listed twice goes unseen."""
    row = "| [`/alpha`](.claude/commands/alpha.md) | again |\n"
    root = _tree(tmp_path, _edit("| first |\n\n| Tool", "| first |\n" + row + "\n| Tool"))
    assert check(root) == ["README.md: command /alpha has 2 rows"]


def test_k4_a_row_must_link_its_own_command_file(tmp_path):
    """Breaks if a command row whose link points at some other file goes unseen."""
    root = _tree(tmp_path, _edit("(.claude/commands/alpha.md)", "(docs/guide.md)"))
    assert check(root) == ["README.md:11: command row /alpha links docs/guide.md"]


def test_k5_a_row_that_is_not_a_linked_command_is_reported(tmp_path):
    """Breaks if a command row that is not a linked command is skipped without a word: its command
    file is then also reported as unlisted, so both lines are expected."""
    root = _tree(tmp_path, _edit("[`/alpha`](.claude/commands/alpha.md)", "`/alpha`"))
    assert check(root) == [
        "README.md:11: command row `/alpha` - not a linked command",
        "README.md: command /alpha has a file and no row",
    ]


def test_t1_a_tools_row_must_name_a_script_under_the_tools_folder(tmp_path):
    """Breaks if a tools row linking something other than a tool script goes unseen."""
    root = _tree(tmp_path, _edit("[t.py](.ai-context/tools/t/t.py)", "[t.py](docs/guide.md)"))
    assert check(root) == [
        "README.md:15: tools row [t.py](docs/guide.md) - names no script under .ai-context/tools/"
    ]


def test_t2_a_tools_table_with_no_rows_is_reported(tmp_path):
    """Breaks if an empty tools table passes, which is what a deleted table or a changed header
    would look like."""
    root = _tree(tmp_path, _edit("| [t.py](.ai-context/tools/t/t.py) | first |\n", ""))
    assert check(root) == ["README.md: the tools table has no rows"]


def test_n1_the_name_in_another_case_is_reported(tmp_path):
    """Breaks if the name written with a capital goes unseen."""
    root = _tree(tmp_path, _edit("It cites", "Contraccord cites"))
    assert check(root) == ["README.md:7: name 'Contraccord' - not 'contraccord'"]


def test_n2_the_name_in_another_form_is_reported(tmp_path):
    """Breaks if the name written with a hyphen in it goes unseen."""
    root = _tree(tmp_path, _edit("It cites", "contra-accord cites"))
    assert check(root) == ["README.md:7: name 'contra-accord' - not 'contraccord'"]


def test_n3_the_first_line_must_be_the_title(tmp_path):
    """Breaks if the title loses its backticks or its name and nothing says so."""
    root = _tree(tmp_path, _edit("# `contraccord`", "# contraccord"))
    assert check(root) == ["README.md:1: title is not # `contraccord`"]
