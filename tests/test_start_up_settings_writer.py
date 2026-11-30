"""The start-up settings writer: what it writes, and every proposal it must refuse.

Every fixture is built under `tmp_path` with fixed bytes and a fixed clock, so each file and each
message below is worked out by hand. Each test pins a whole file, a whole stdout or the whole list
of stderr lines, never a substring: a write that gained or lost a byte, or a refusal that stopped
firing or began to fire twice, must fail the pin. No test reads the real `tasks/`. Only the
test of what the suite's own readers accept reads this repository's real files, and it says so.

The refusals are the point of the tool. The approval flag is only a word on a command line, so the
script's exit code is the one place a bad proposal is stopped; each clause of each refusal has a
case that plants the bad value and shows the tree unchanged.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / ".ai-context" / "tools" / "start-up" / "write_settings.py"
READER = REPO / ".ai-context" / "tools" / "project-settings" / "project_settings.py"

CLOCK = lambda: datetime(2026, 12, 1, 9, 5, tzinfo=timezone.utc)  # noqa: E731
PREFIX = "write_settings refused: "
SECTIONS = ["## Settings", "## Project parameters", "## Invariants", "## This project's protected files"]
USAGE = (
    "write_settings.py takes no argument, or --approve alone; it writes the project's settings "
    "from tasks/start-up-proposal.md."
)

CURRENT = {
    "code_dirs": ["tests"],
    "interpreter": "py",
    "approver": "Example Owner",
    "invariants_heading": "## Invariants",
    "strategist_documents": [],
}
GOOD = {
    "code_dirs": ["tests"],
    "interpreter": "py",
    "approver": "Ada L.",
    "invariants_heading": "## Invariants",
    "strategist_documents": ["docs/", "README.md"],
}
PARAMS = ["- **The owner:** Ada L.", "- **The code directories:** `tests/`."]
INVARIANTS = ["1. Nothing leaves."]
PROTECTED = ["- `config/x.yaml`"]

CLAUDE_SEED = (
    "# CLAUDE.md\n\n## Project parameters\n\nold params\n\n## Invariants\n\nNone yet.\n\n"
    "## This project's protected files\n\nNone yet.\n"
)
SESSION_SEED = (
    "# Session record\n\n"
    "Written: 2026-01-01 00:00 UTC by architecture-strategist. Reason: on demand (seeded).\n\n"
    "## Repo\n"
)


def _import(name: str, path: Path):
    """Load a module by path under a name registered in `sys.modules`, because a dataclass in a
    module that uses deferred annotations looks its own module up there."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def mod():
    return _import("_s02_write_settings", SCRIPT)


def proposal_text(settings=GOOD, params=PARAMS, inv=INVARIANTS, prot=PROTECTED, order=None,
                  blocks=1, drop=None, extra_key=None) -> str:
    data = dict(settings)
    if extra_key:
        data[extra_key] = 1
    block = "```json\n" + json.dumps(data, indent=2) + "\n```\n"
    bodies = {
        "## Settings": "\n" + block * blocks,
        "## Project parameters": "\n" + "\n".join(params) + "\n",
        "## Invariants": "\n" + "\n".join(inv) + "\n",
        "## This project's protected files": "\n" + "\n".join(prot) + "\n",
    }
    names = [n for n in (order or SECTIONS) if n != drop]
    return "Notes for the owner, ignored.\n\n" + "\n".join(n + "\n" + bodies[n] for n in names)


def build(tmp_path: Path, settings=GOOD, proposal="default", claude=CLAUDE_SEED,
          session=SESSION_SEED, marker=False, **proposal_kw) -> Path:
    """A project under tmp_path: folders that exist (`tests/sub`, `tests/unit`, `docs`), a file
    `afile`, a folder `outside` beside the project, and the four files the writer reads."""
    root = tmp_path / "proj"
    for d in ("tests/sub", "tests/unit", "docs", ".ai-context", "tasks"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "afile").write_bytes(b"x")
    (tmp_path / "outside").mkdir(exist_ok=True)
    (root / ".ai-context" / "project.json").write_bytes((json.dumps(CURRENT, indent=2) + "\n").encode())
    if proposal == "default":
        proposal = proposal_text(settings, **proposal_kw)
    if proposal is not None:
        (root / "tasks" / "start-up-proposal.md").write_bytes(proposal.encode("utf-8"))
    if claude is not None:
        (root / "CLAUDE.md").write_bytes(claude.encode("utf-8"))
    if session is not None:
        (root / ".ai-context" / "SESSION.md").write_bytes(session.encode("utf-8"))
    if marker:
        (root / ".ai-context" / "started").write_bytes(b"earlier\n")
    return root


def snapshot(tmp_path: Path) -> dict:
    return {p.relative_to(tmp_path).as_posix(): p.read_bytes()
            for p in sorted(tmp_path.rglob("*")) if p.is_file()}


def run(mod, root, argv, capsysbinary):
    code = mod.main(argv, root=root, now=CLOCK)
    out, err = capsysbinary.readouterr()
    return code, out.decode("utf-8"), err.decode("utf-8")


GOOD_PROJECT_JSON = (
    '{\n  "code_dirs": [\n    "tests"\n  ],\n  "interpreter": "py",\n  "approver": "Ada L.",\n'
    '  "invariants_heading": "## Invariants",\n  "strategist_documents": [\n    "docs/",\n'
    '    "README.md"\n  ]\n}\n'
)
GOOD_CLAUDE = (
    "# CLAUDE.md\n\n## Project parameters\n\n- **The owner:** Ada L.\n"
    "- **The code directories:** `tests/`.\n\n## Invariants\n\n1. Nothing leaves.\n\n"
    "## This project's protected files\n\n- `config/x.yaml`\n"
)
GOOD_SESSION = (
    "# Session record\n\n"
    "Written: 2026-12-01 09:05 UTC by start-up. Reason: on demand (project settings written).\n\n"
    "## Repo\n"
)


def test_a_good_proposal_writes_four_files(mod, tmp_path, capsysbinary):
    """Breaks if any of the four writes differs from the specified bytes: the settings file's
    layout, the three CLAUDE.md sections, SESSION.md's `Written:` line or the marker's text, or
    the report of what was written."""
    root = build(tmp_path)
    code, out, err = run(mod, root, ["--approve"], capsysbinary)
    assert (code, err) == (0, "")
    assert out == (
        "wrote .ai-context/project.json\nwrote CLAUDE.md\nwrote .ai-context/SESSION.md\n"
        "wrote .ai-context/started\n"
    )
    assert (root / ".ai-context" / "project.json").read_bytes() == GOOD_PROJECT_JSON.encode()
    assert (root / "CLAUDE.md").read_bytes() == GOOD_CLAUDE.encode()
    assert (root / ".ai-context" / "SESSION.md").read_bytes() == GOOD_SESSION.encode()
    assert (root / ".ai-context" / "started").read_bytes() == b"2026-12-01 09:05 UTC\n"


EXPECTED_DIFF = (
    "--- a/.ai-context/project.json\n+++ b/.ai-context/project.json\n"
    "@@ -3,7 +3,10 @@\n"
    '     "tests"\n'
    "   ],\n"
    '   "interpreter": "py",\n'
    '-  "approver": "Example Owner",\n'
    '+  "approver": "Ada L.",\n'
    '   "invariants_heading": "## Invariants",\n'
    '-  "strategist_documents": []\n'
    '+  "strategist_documents": [\n'
    '+    "docs/",\n'
    '+    "README.md"\n'
    "+  ]\n"
    " }\n"
    "--- a/CLAUDE.md\n+++ b/CLAUDE.md\n"
    "@@ -2,12 +2,13 @@\n"
    " \n"
    " ## Project parameters\n"
    " \n"
    "-old params\n"
    "+- **The owner:** Ada L.\n"
    "+- **The code directories:** `tests/`.\n"
    " \n"
    " ## Invariants\n"
    " \n"
    "-None yet.\n"
    "+1. Nothing leaves.\n"
    " \n"
    " ## This project's protected files\n"
    " \n"
    "-None yet.\n"
    "+- `config/x.yaml`\n"
    "--- a/.ai-context/SESSION.md\n+++ b/.ai-context/SESSION.md\n"
    "@@ -1,5 +1,5 @@\n"
    " # Session record\n"
    " \n"
    "-Written: 2026-01-01 00:00 UTC by architecture-strategist. Reason: on demand (seeded).\n"
    "+Written: 2026-12-01 09:05 UTC by start-up. Reason: on demand (project settings written).\n"
    " \n"
    " ## Repo\n"
    "would write .ai-context/started\n"
)


def test_without_the_flag_nothing_is_written(mod, tmp_path, capsysbinary):
    """Breaks if the check form writes a file, or prints anything but the diff of each changed
    file and the marker it would write."""
    root = build(tmp_path)
    before = snapshot(tmp_path)
    code, out, err = run(mod, root, [], capsysbinary)
    assert (code, err) == (0, "")
    assert snapshot(tmp_path) == before
    assert out == EXPECTED_DIFF


def _crlf(text: str) -> str:
    return text.replace("\n", "\r\n")


REPLACE_BEFORE = _crlf(
    "preamble\n# Title\n\n## Project parameters\n\nold params\n### Inside\ninside text\n\n"
    "# Top level\ntop text\n\n## Invariants - do not relax\nold inv\n\n"
    "## Other section\nkeep me\n\n## This project's protected files\nold prot\n\n"
    "## Tail\ntail text\n"
)
REPLACE_AFTER = _crlf(
    "preamble\n# Title\n\n## Project parameters\n\n- **The owner:** Ada L.\n"
    "- **The code directories:** `tests/`.\n\n# Top level\ntop text\n\n"
    "## Invariants - do not relax\n\n1. Nothing leaves.\n\n"
    "## Other section\nkeep me\n\n## This project's protected files\n\n- `config/x.yaml`\n\n"
    "## Tail\ntail text\n"
)
APPEND_BEFORE = _crlf("# Title\n\n## Project parameters\n\nold params\n\n## Other\nkeep me")
assert not APPEND_BEFORE.endswith("\n")  # the fixture is about a file with no final newline
APPEND_AFTER = _crlf(
    "# Title\n\n## Project parameters\n\n- **The owner:** Ada L.\n"
    "- **The code directories:** `tests/`.\n\n## Other\nkeep me\n\n"
    "## Invariants\n\n1. Nothing leaves.\n\n## This project's protected files\n\n"
    "- `config/x.yaml`\n"
)


@pytest.mark.parametrize("before, after", [(REPLACE_BEFORE, REPLACE_AFTER),
                                           (APPEND_BEFORE, APPEND_AFTER)],
                         ids=["replace", "append"])
def test_other_sections_are_byte_identical(before, after, mod, tmp_path, capsysbinary):
    """Breaks if the writer touches any byte outside the three sections: a `# ` heading ends a
    region, a `###` line stays inside one, CRLF is kept, and a section that is absent is appended
    (after a line ending the file lacked) instead of skipped or refused."""
    root = build(tmp_path, claude=before)
    code, _out, err = run(mod, root, ["--approve"], capsysbinary)
    assert (code, err) == (0, "")
    assert (root / "CLAUDE.md").read_bytes() == after.encode()


def _not_folder(d):
    return f"code_dirs entry {d!r} is not a folder in the project; start-up creates no folder"


def _not_canonical(d):
    return (f"code_dirs entry {d!r} is not the canonical path of a folder inside the project (a "
            "trailing slash, '.', '..', a doubled slash, an absolute path, a link or a different "
            "case)")


def _approver(a):
    return (f"approver {a!r} must be words of no space, comma, pipe or control character, joined "
            "by single spaces")


def _overlap(entry, folder):
    return f"strategist_documents entry {entry!r} overlaps {folder!r}"


def _heading(h):
    return f"invariants_heading {h!r} must start with '## ' and hold no control character"


def _with(**changes):
    return {**GOOD, **changes}


def _case_expected(root):
    """Where the host's file system folds case, `TESTS` is a folder that is not canonical; where
    it does not, it is no folder at all."""
    return [PREFIX + (_not_canonical("TESTS") if (root / "TESTS").is_dir() else _not_folder("TESTS"))]


def _backslash(root):
    d = "tests\\sub"
    lines = [f"code_dirs entry {d!r} must use forward slashes"]
    if not (root / d).is_dir():  # a POSIX host: the backslash is a name character
        lines.append(_not_folder(d))
    return [PREFIX + l for l in lines]


def _p(*lines):
    return [PREFIX + l for l in lines]


SECTION_ORDER = [SECTIONS[0], SECTIONS[2], SECTIONS[1], SECTIONS[3]]
ADA = "Ada L."
REFUSALS = [
    ("marker", dict(marker=True), _p(
        ".ai-context/started exists: start-up has already written this project's settings; the "
        "owner deletes the file by hand to run it again")),
    ("interpreter-differs", dict(settings=_with(interpreter="python3")), _p(
        "interpreter 'python3' differs from the project's 'py'; the interpreter is set at "
        "install, by committing .ai-context/project.json before installing (see Before you "
        "install in the template's README)")),
    ("approver-comma", dict(settings=_with(approver="Ada, L.")), _p(_approver("Ada, L."))),
    ("approver-pipe", dict(settings=_with(approver="Ada|L")), _p(_approver("Ada|L"))),
    ("approver-tab", dict(settings=_with(approver="Ada\x09L")), _p(_approver("Ada\x09L"))),
    ("approver-double-space", dict(settings=_with(approver="Ada  L")), _p(_approver("Ada  L"))),
    ("approver-leading-space", dict(settings=_with(approver=" Ada")), _p(_approver(" Ada"))),
    ("approver-trailing-space", dict(settings=_with(approver="Ada ")), _p(_approver("Ada "))),
    ("code-dir-missing", dict(settings=_with(code_dirs=["tests", "missing"])),
     _p(_not_folder("missing"))),
    ("code-dir-is-file", dict(settings=_with(code_dirs=["tests", "afile"])),
     _p(_not_folder("afile"))),
    ("code-dir-trailing-slash", dict(settings=_with(code_dirs=["tests/"])),
     _p(_not_canonical("tests/"))),
    ("code-dir-dot", dict(settings=_with(code_dirs=["tests", "."])), _p(_not_canonical("."))),
    ("code-dir-parent", dict(settings=_with(code_dirs=["tests", "../outside"])),
     _p(_not_canonical("../outside"))),
    ("code-dir-case", dict(settings=_with(code_dirs=["tests", "TESTS"])), _case_expected),
    ("code-dir-backslash", dict(settings=_with(code_dirs=["tests", "tests\\sub"])), _backslash),
    ("doc-under-code", dict(settings=_with(strategist_documents=["tests/notes.md"])),
     _p(_overlap("tests/notes.md", "tests"))),
    ("doc-contains-code",
     dict(settings=_with(code_dirs=["tests/unit"], strategist_documents=["tests/"])),
     _p(_overlap("tests/", "tests/unit"))),
    ("doc-casefold", dict(settings=_with(strategist_documents=["TESTS/x.md"])),
     _p(_overlap("TESTS/x.md", "tests"))),
    ("doc-ai-context", dict(settings=_with(strategist_documents=[".ai-context/notes/"])),
     _p(_overlap(".ai-context/notes/", ".ai-context"))),
    ("doc-claude", dict(settings=_with(strategist_documents=[".claude/x.md"])),
     _p(_overlap(".claude/x.md", ".claude"))),
    ("doc-tasks", dict(settings=_with(strategist_documents=["tasks/"])),
     _p(_overlap("tasks/", "tasks"))),
    ("heading-no-hashes", dict(settings=_with(invariants_heading="Invariants")),
     _p(_heading("Invariants"))),
    ("heading-control", dict(settings=_with(invariants_heading="## Inv\x0a")),
     _p(_heading("## Inv\x0a"))),
    ("heading-collides", dict(settings=_with(invariants_heading="## Project parameters")), _p(
        "CLAUDE.md line '## Project parameters' matches more than one target heading "
        "(parameters, invariants)")),
    ("proposal-missing", dict(proposal=None), _p("tasks/start-up-proposal.md is missing or is not UTF-8")),
    ("proposal-section-missing", dict(drop="## Invariants"), _p(
        f"tasks/start-up-proposal.md: expected the sections {SECTIONS} in this order, found "
        f"{[s for s in SECTIONS if s != '## Invariants']}")),
    ("proposal-section-order", dict(order=SECTION_ORDER), _p(
        f"tasks/start-up-proposal.md: expected the sections {SECTIONS} in this order, found "
        f"{SECTION_ORDER}")),
    ("settings-two-blocks", dict(blocks=2), _p(
        "tasks/start-up-proposal.md, section Settings: expected one json block and nothing "
        "else, found 2 block(s)")),
    ("reader-refuses", dict(extra_key="extra"), _p(
        "project settings: tasks/start-up-proposal.md, section Settings has an unknown key "
        "'extra'")),
    ("claude-missing", dict(claude=None), _p("CLAUDE.md is missing or is not UTF-8")),
    ("claude-heading-twice",
     dict(claude=CLAUDE_SEED + "\n## Project parameters\n\nagain\n"),
     _p("CLAUDE.md has 2 lines matching the parameters heading; expected at most one")),
    ("session-no-written", dict(session="# Session record\n\n## Repo\n"),
     _p(".ai-context/SESSION.md has no line starting 'Written: '")),
    ("two-refusals", dict(settings=_with(approver="Ada, L.", code_dirs=["tests", "missing"])),
     _p(_approver("Ada, L."), _not_folder("missing"))),
]


@pytest.mark.parametrize("kwargs, expected", [r[1:] for r in REFUSALS], ids=[r[0] for r in REFUSALS])
def test_each_refusal(kwargs, expected, mod, tmp_path, capsysbinary):
    """Breaks if a bad proposal is written, or is refused with a different list of reasons: a
    refusal that stopped firing, fired twice, or hid another. Each case plants one bad value in
    an otherwise good project, runs the writing form, and shows exit 1, the exact stderr lines
    and an unchanged tree."""
    root = build(tmp_path, **kwargs)
    before = snapshot(tmp_path)
    code, out, err = run(mod, root, ["--approve"], capsysbinary)
    if callable(expected):
        expected = expected(root)
    assert (code, out, err.splitlines()) == (1, "", expected)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("argv", [["x"], ["--approve", "x"], ["--approve", "--approve"],
                                  ["--APPROVE"], [""]],
                         ids=["x", "--approve-x", "--approve-twice", "--APPROVE", "empty"])
def test_any_other_argument_is_refused(argv, mod, tmp_path, capsysbinary):
    """Breaks if an argument list other than none or `--approve` alone is accepted, so a path or
    a second flag could change what the script writes, or if the refusal echoes the argument."""
    root = build(tmp_path)
    before = snapshot(tmp_path)
    code, out, err = run(mod, root, argv, capsysbinary)
    assert (code, out, err) == (2, "", USAGE + "\n")
    assert snapshot(tmp_path) == before


def test_an_interrupted_write_leaves_no_marker(mod, tmp_path, monkeypatch):
    """Breaks if the marker is written before the other files, so a run that dies midway leaves
    a marker and the project can never be finished by a re-run."""
    root = build(tmp_path)
    real = mod._write

    def failing(path, data):
        if Path(path).name == "SESSION.md":
            raise OSError("disk full")
        real(path, data)

    monkeypatch.setattr(mod, "_write", failing)
    with pytest.raises(OSError):
        mod.main(["--approve"], root=root, now=CLOCK)
    assert not (root / ".ai-context" / "started").exists()
    assert (root / "CLAUDE.md").read_bytes() == GOOD_CLAUDE.encode()  # the writes before it landed


OVERLAP_CODE = ["planted-a", "planted-b/nested"]
OVERLAP_DOCS = [
    ["planted-a/"], ["planted-a/sub/"], ["planted-b/"], ["planted-a/x.md"],
    [".claude/agents/"], ["PLANTED-A/"], ["planted-a-old/"], ["notes/", "README.md"],
    [".ai-context/x.md"], ["tasks/t/plan.md"], [".claude/"], ["planted-b/nested/x/"],
]


def test_the_overlap_rule_agrees_with_the_guard_test(mod):
    """Breaks if the writer's copy of the overlap rule drifts from the rule the guard's test
    applies after the fact, so the writer accepts a list the suite then turns red on, or refuses
    one the suite accepts. Imports the guard's test module for its function."""
    guard_test = _import("_s02_guard_test", REPO / "tests" / "test_strategist_edit_guard.py")
    results = []
    for docs in OVERLAP_DOCS:
        got = mod.document_overlap_errors(docs, OVERLAP_CODE)
        assert got == guard_test.document_overlap_errors(docs, OVERLAP_CODE), docs
        results.append(got)
    assert len([r for r in results if r]) >= 9 and [] in results


def test_written_files_pass_the_suites_readers(mod, tmp_path, capsysbinary):
    """Reads this repository's real session-record schema, deliberately. Breaks if the settings
    file the writer produces is refused by the reader, if the Project parameters line no longer
    matches `code_dirs` under the guard test's own check, or if the new `Written:` line violates
    the session record's schema, so a start-up leaves a suite that is red."""
    guard_test = _import("_s02_guard_test2", REPO / "tests" / "test_strategist_edit_guard.py")
    schema_test = _import("_s02_schema_test", REPO / "tests" / "test_session_record_schema.py")
    reader = _import("_s02_reader", READER)
    root = build(tmp_path)
    assert run(mod, root, ["--approve"], capsysbinary)[0] == 0
    path = root / ".ai-context" / "project.json"
    settings = reader.load(path)
    assert reader.parse(path.read_bytes(), "x") == settings
    claude = (root / "CLAUDE.md").read_text(encoding="utf-8")
    assert guard_test.code_dirs_errors(claude, settings.code_dirs) == []
    schema = schema_test.parse_schema(
        schema_test.README.read_text(encoding="utf-8"),
        schema_test.PLAN_TEMPLATE.read_text(encoding="utf-8"),
        schema_test.CHECKPOINT.read_text(encoding="utf-8"),
    )
    written = [l for l in (root / ".ai-context" / "SESSION.md").read_text(encoding="utf-8").splitlines()
               if l.startswith("Written: ")]
    assert len(written) == 1
    assert schema_test._written_violations(written[0], 1, schema) == []


def test_a_copied_writer_runs_end_to_end(tmp_path):
    """Breaks if the script depends on this repository's layout or the test's environment: a copy
    in another project, run isolated (`-I`), checks without writing, then writes and leaves the
    marker, and a second writing run is refused."""
    root = build(tmp_path)
    tool = root / ".ai-context" / "tools" / "start-up"
    tool.mkdir(parents=True)
    (root / ".ai-context" / "tools" / "project-settings").mkdir()
    shutil.copyfile(SCRIPT, tool / "write_settings.py")
    shutil.copyfile(READER, root / ".ai-context" / "tools" / "project-settings" / "project_settings.py")

    def go(*argv):
        return subprocess.run([sys.executable, "-I", str(tool / "write_settings.py"), *argv],
                              cwd=tmp_path, capture_output=True)

    check = go()
    assert check.returncode == 0, check
    assert not (root / ".ai-context" / "started").exists()
    wrote = go("--approve")
    assert wrote.returncode == 0, wrote
    assert (root / ".ai-context" / "started").exists()
    assert go("--approve").returncode == 1


def test_the_tool_imports_only_what_it_needs():
    """Breaks if the tool gains `subprocess` (so git), a network module or any third-party
    import. The static offline scan does not see a subprocess call; this does."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module.split(".")[0])
    assert imported == {"__future__", "datetime", "difflib", "importlib", "json", "os", "pathlib",
                        "re", "sys"}
