"""The strategist's edit guard: a PreToolUse hook that lets the architecture-strategist edit, inside
the repository, only the documents it lists, and a check that `.claude/settings.json` keeps it
wired, started by the interpreter the project settings name.

The guard allows two lists and refuses everything else inside the repository: the documents
written in the guard, and `strategist_documents` in the project settings. The settings file and
the guard's own folder are refused by name before the settings are read. A path outside the
repository passes. The hook is the second layer under the written role boundary, not a
replacement for it. Each clause of the script is pinned here on synthetic payloads, so a clause
that stops working fails a named test rather than quietly turning the layer off.

Paths are built with `ntpath` or `posixpath` on two invented roots, never with escaped literals
and never from this host, so a fixture and the script see the same string and the tests mean the
same on any host (a doubled-backslash needle in a single-backslash haystack passes for the wrong
reason). Settings are planted in temporary directories. The real settings file is read only by
the tests that say so.

CLAUDE.md is read only by the test that says so. The code directories its "Project parameters"
line lists are held to the settings file's, so an edit of either alone is named. The project's
document list is held clear of the code folders and the development system's own folders by a
helper here, not by the guard, which no longer reads the code folders.
"""

import importlib.util
import json
import ntpath
import os
import posixpath
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SETTINGS_REL = ".claude/settings.json"
SCRIPT_REL = ".ai-context/tools/strategist-edit-guard/strategist_edit_guard.py"
READER_REL = ".ai-context/tools/project-settings/project_settings.py"
CLAUDE_REL = "CLAUDE.md"
CODE_DIRS_LABEL = "- **The code directories:** "
# The synthetic wiring tests' command, under PLANTED's invented interpreter. Written out, not
# built by guard_wiring_errors, so that it pins what that function builds.
COMMAND = "planted/bin/python3 " + SCRIPT_REL
TOOLS = ("Edit", "Write", "NotebookEdit")
WIN_ROOT = ntpath.join("C:\\", "work", "proj")
POSIX_ROOT = "/work/proj"
STRATEGIST = "architecture-strategist"
PLANTED = {
    "code_dirs": ["planted-a", "planted-b/nested"],
    # Invented, so that no real project's interpreter equals it and the planted-red tests do
    # not pass for the wrong reason in a project that really runs `python3`.
    "interpreter": "planted/bin/python3",
    "approver": "Ada",
    "invariants_heading": "## Rules",
    "strategist_documents": ["notes/", "planted-doc.md"],
}
# The generic list, written out here so that a change to the guard's list shows as a diff of
# this file as well.
GENERIC = (
    "CLAUDE.md",
    ".ai-context/README.md",
    ".ai-context/loop.md",
    ".ai-context/plans.md",
    ".ai-context/routing.md",
    ".ai-context/session-record.md",
    ".ai-context/principles.md",
    ".ai-context/principles/rules.md",
    ".ai-context/principles/log.md",
    ".ai-context/development-principles.md",
    ".ai-context/SESSION.md",
    ".ai-context/open-work.md",
    ".ai-context/ideas/",
    ".ai-context/templates/",
    ".claude/commands/",
)

_spec = importlib.util.spec_from_file_location("strategist_edit_guard", REPO_ROOT / SCRIPT_REL)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

PASS = (0, "")
FORMS = ("windows", "posix")


def _root(form: str) -> str:
    return WIN_ROOT if form == "windows" else POSIX_ROOT


def _p(form: str, *parts: str) -> str:
    """A path under the invented root of `form`, joined by that form's own module."""
    module = ntpath if form == "windows" else posixpath
    return module.join(_root(form), *parts)


def _rel(form: str, rel: str) -> str:
    """A path under the invented root from a repository-relative path written with slashes."""
    return _p(form, *rel.split("/"))


@pytest.fixture
def settings(tmp_path) -> Path:
    path = tmp_path / "project.json"
    path.write_text(json.dumps(PLANTED), encoding="utf-8")
    return path


def _plant(path: Path, **fields) -> Path:
    path.write_text(json.dumps({**PLANTED, **fields}), encoding="utf-8")
    return path


def _raw(tool: str, path, agent_type="__strategist__", field=None) -> bytes:
    """A payload for `tool` aimed at `path`; `agent_type` omitted when None-marker `absent`."""
    if field is None:
        field = "notebook_path" if tool == "NotebookEdit" else "file_path"
    payload = {"tool_name": tool, "tool_input": {field: path}}
    if agent_type == "__strategist__":
        payload["agent_type"] = STRATEGIST
    elif agent_type != "absent":
        payload["agent_type"] = agent_type
    return json.dumps(payload).encode("utf-8")


def _refused(tool: str, d: str) -> tuple[int, str]:
    return (
        2,
        f"strategist-edit-guard: the architecture-strategist may not {tool} a file under {d}/. "
        'Code goes to a coder (.claude/agents/architecture-strategist.md, "Role boundaries").',
    )


def _not_listed(tool: str) -> tuple[int, str]:
    return (
        2,
        f"strategist-edit-guard: the architecture-strategist may not {tool} this file. Inside "
        "the repository it may edit only the documents listed in this guard and the files and "
        "folders strategist_documents names in .ai-context/project.json; code goes to a coder "
        '(.claude/agents/architecture-strategist.md, "Role boundaries").',
    )


def _unreadable(tool: str, field: str, found: str) -> tuple[int, str]:
    return (
        2,
        f"strategist-edit-guard: refused {tool} by the architecture-strategist: "
        f"tool_input.{field} is not an absolute path ({found}). The guard lets the "
        "architecture-strategist write only where it can place the target inside or outside "
        "the repository.",
    )


def _settings_refused(tool: str) -> tuple[int, str]:
    return (
        2,
        f"strategist-edit-guard: the architecture-strategist may not {tool} "
        ".ai-context/project.json. It lists the project's documents this guard allows, so "
        "changing it is the owner's (.ai-context/README.md, \"The protected surface\").",
    )


def _settings_failed(tool: str, error: str) -> tuple[int, str]:
    return (
        2,
        f"strategist-edit-guard: refused {tool} by the architecture-strategist: the project "
        f"settings could not be loaded ({error}). The guard refuses every "
        "architecture-strategist edit inside the repository until .ai-context/project.json "
        "loads, and fixing it is the owner's.",
    )


@pytest.mark.parametrize("form", FORMS)
def test_strategist_edit_of_settings_file_is_refused(form, settings):
    """Breaks if this fails: the strategist can edit the file that configures the guard, and
    so open any folder by adding one line."""
    p = _p(form, ".ai-context", "project.json")
    assert guard.decide(_raw("Edit", p), _root(form), settings) == _settings_refused("Edit")


@pytest.mark.parametrize("state", ["missing", "not-json"])
def test_settings_file_is_refused_without_reading_it(state, tmp_path):
    """Breaks if this fails: the refusal of the settings file depends on reading it, which is
    circular, and a broken file changes what the strategist may edit."""
    path = tmp_path / "absent.json"
    if state == "not-json":
        path.write_text("{", encoding="utf-8")
    p = _p("windows", ".ai-context", "project.json")
    assert guard.decide(_raw("Edit", p), WIN_ROOT, path) == _settings_refused("Edit")


def test_tools_dir_is_refused_without_reading_settings(tmp_path):
    """Breaks if this fails: the guard's own folder is open whenever the settings are broken."""
    p = _p("windows", ".ai-context", "tools", "x.py")
    assert guard.decide(_raw("Edit", p), WIN_ROOT, tmp_path / "absent.json") == _refused(
        "Edit", ".ai-context/tools"
    )


@pytest.mark.parametrize("form", FORMS)
def test_strategist_edit_under_tools_is_refused(form, settings):
    """Breaks if this fails: the guard's own folder, and the tools the strategist is approved
    to run, can be edited by the strategist."""
    p = _p(form, ".ai-context", "tools", "x.py")
    if form == "windows":
        assert "\\" in p and "\\\\" not in p  # needle and haystack in one representation
    assert guard.decide(_raw("Edit", p), _root(form), settings) == _refused(
        "Edit", ".ai-context/tools"
    )


@pytest.mark.parametrize("tool", TOOLS)
def test_each_writing_tool_is_refused(tool, settings):
    """Breaks if this fails: one of the three writing tools is not guarded."""
    name = "n.ipynb" if tool == "NotebookEdit" else "x.py"
    got = guard.decide(_raw(tool, _p("windows", "planted-a", name)), WIN_ROOT, settings)
    assert got == _not_listed(tool)


@pytest.mark.parametrize("agent_type", ["coder", "general-purpose", None])
def test_other_agent_type_passes(agent_type, settings):
    """Breaks if this fails: the guard refuses a coder's edits, which is the work path itself."""
    raw = _raw("Edit", _p("windows", "planted-a", "x.py"), agent_type)
    assert guard.decide(raw, WIN_ROOT, settings) == PASS


def test_absent_agent_type_passes(settings):
    """Breaks if this fails: a session without the `agent` setting is treated as the
    strategist, so a plain session cannot edit code."""
    raw = _raw("Edit", _p("windows", "planted-a", "x.py"), "absent")
    assert guard.decide(raw, WIN_ROOT, settings) == PASS


@pytest.mark.parametrize("agent_type", ["coder", "absent"])
def test_non_strategist_passes_when_settings_are_broken(agent_type, tmp_path):
    """Breaks if this fails: a broken settings file blocks every agent, the work path
    included, because the settings are read before the strategist is identified."""
    raw = _raw("Edit", _p("windows", "planted-a", "x.py"), agent_type)
    assert guard.decide(raw, WIN_ROOT, tmp_path / "absent.json") == PASS


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("rel", [
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".claude/agents/coder.md",
    ".ai-context/archive/x.md",
    "planted-a/x.py",
    "data/x.csv",
    "tasks/t/probe.py",
    "tasks/t/probe.cmd",
], ids=lambda rel: rel)
def test_strategist_edit_off_the_lists_is_refused(form, rel, settings):
    """Breaks if this fails: a path on neither list is open to the strategist, so the harness
    settings, the agent definitions, a code folder, a folder nobody listed or a script under
    tasks/ can be edited by it. The two script rows differ in the dot: a name that merely ends
    in the letters "md" is not a Markdown file."""
    p = _rel(form, rel)
    if form == "windows":
        assert "\\" in p and "\\\\" not in p  # needle and haystack in one representation
    assert guard.decide(_raw("Edit", p), _root(form), settings) == _not_listed("Edit")


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("rel", [
    "CLAUDE.md.bak",
    ".ai-context/SESSION.md.bak",
    "planted-doc.md.bak",
    ".ai-context/project.json.bak",
    ".ai-context/ideas-old/x.md",
    ".ai-context/principles/other.md",
    ".claude/commands-old/x.md",
    "notes-old/x.md",
    "tasks-old/x.md",
    ".ai-context/tools-old/x.py",
    "planted-a-old/x.py",
], ids=lambda rel: rel)
def test_near_miss_of_a_listed_path_is_refused(form, rel, settings):
    """Breaks if this fails: a file entry or a by-name check matches as a prefix, or a folder
    match drops its separator, so a sibling of a listed path is open to the strategist."""
    p = _rel(form, rel)
    assert guard.decide(_raw("Edit", p), _root(form), settings) == _not_listed("Edit")


LISTED = [
    "CLAUDE.md",
    ".ai-context/README.md",
    ".ai-context/loop.md",
    ".ai-context/plans.md",
    ".ai-context/routing.md",
    ".ai-context/session-record.md",
    ".ai-context/principles.md",
    ".ai-context/principles/rules.md",
    ".ai-context/principles/log.md",
    ".ai-context/development-principles.md",
    ".ai-context/SESSION.md",
    ".ai-context/open-work.md",
    ".ai-context/ideas/log.md",
    ".ai-context/templates/kickoff.md",
    ".claude/commands/checkpoint.md",
    "tasks/t/plan.md",
    "notes/x.md",
    "planted-doc.md",
    "tasks/t/_ai_session_id.log",
]


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("rel", LISTED, ids=lambda rel: rel)
def test_listed_path_passes(form, rel, settings):
    """Breaks if this fails: a document the loop has the strategist write is refused, so the
    loop stops at its next write of that file."""
    assert guard.decide(_raw("Edit", _rel(form, rel)), _root(form), settings) == PASS


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("rel", ["tasks/t/x_ai_session_id.log", ".ai-context/_ai_session_id.log"],
                         ids=lambda rel: rel)
def test_session_log_rule_is_exact(form, rel, settings):
    """Breaks if this fails: the session-log rule matches by suffix or outside tasks/, so a
    file merely ending in the log's name, or a log in another folder, is open to the
    strategist."""
    assert guard.decide(_raw("Edit", _rel(form, rel)), _root(form), settings) == _not_listed("Edit")


def test_session_log_name_is_read_in_the_roots_own_form(settings):
    """Breaks if this fails: the session-log rule splits a POSIX name at a backslash, which is
    an ordinary character there, so a file whose name merely ends in a backslash followed by the
    log's name is taken for the log and is open to the strategist."""
    p = posixpath.join(POSIX_ROOT, "tasks", "t", "x" + ntpath.sep + "_ai_session_id.log")
    assert ntpath.sep in p  # the backslash is in the name, not a separator
    assert guard.decide(_raw("Edit", p), POSIX_ROOT, settings) == _not_listed("Edit")


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("rel", [".ai-context/ideas", "CLAUDE.md/x"], ids=lambda rel: rel)
def test_a_folder_entry_is_not_a_file_and_a_file_entry_is_not_a_folder(form, rel, settings):
    """Breaks if this fails: a folder entry also matches its own bare path, or a file entry also
    matches everything below it, so a name that is the folder itself, or a path under a
    document, is open to the strategist."""
    assert guard.decide(_raw("Edit", _rel(form, rel)), _root(form), settings) == _not_listed("Edit")


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("rel", ["tasks/t/plan.md", "tasks/t/_ai_session_id.log"],
                         ids=lambda rel: rel)
def test_tasks_rules_sit_behind_the_settings_read(form, rel, tmp_path):
    """Breaks if this fails: a file under tasks/ is allowed without the settings loading, so a
    broken settings file no longer refuses every edit inside the repository. Each row is
    decided by one of the two tasks/ rules alone: a Markdown file and the session log."""
    path = tmp_path / "absent.json"
    error = f"ProjectSettingsError: project settings: cannot read {path}"
    got = guard.decide(_raw("Edit", _rel(form, rel)), _root(form), path)
    assert got == _settings_failed("Edit", error)


@pytest.mark.parametrize("form, path", [
    ("windows", "C:/work/proj/notes/x.md"),
    ("windows", ntpath.join(WIN_ROOT, "TASKS", "T", "PLAN.MD")),
    ("windows", ntpath.join(WIN_ROOT, "TASKS", "T", "_AI_SESSION_ID.LOG")),
    ("posix", "/work/proj/other/../notes/x.md"),
], ids=["windows-forward-slashes", "windows-upper-markdown", "windows-upper-session-log",
        "posix-dot-dot"])
def test_path_forms_of_a_listed_path_pass(form, path, settings):
    """Breaks if this fails: a listed path in another spelling is refused, or the Markdown test
    or the session-log name test reads the unfolded path, so the same file is open in one
    spelling and shut in another."""
    assert guard.decide(_raw("Edit", path), _root(form), settings) == PASS


def test_planted_settings_replace_this_repositorys(settings):
    """Reads this repository's own settings file, deliberately. Breaks if this fails: the old
    list survives beside the file, so the settings do not decide what is allowed."""
    real = guard.load_reader().load(guard.SETTINGS).strategist_documents
    assert real and not set(real) & set(PLANTED["strategist_documents"])
    for entry in real:
        rel = entry + "x.md" if entry.endswith("/") else entry
        got = guard.decide(_raw("Edit", _rel("windows", rel)), WIN_ROOT, settings)
        assert got == _not_listed("Edit"), entry
    assert guard.decide(_raw("Edit", _rel("windows", "notes/x.md")), WIN_ROOT, settings) == PASS


@pytest.mark.parametrize("form, path", [
    ("windows", ntpath.join("C:\\", "export", "S", "planted-a", "x.py")),
    ("windows", ntpath.join("C:\\", "work", "proj-old", "planted-a", "x.py")),
    ("posix", posixpath.join("/export", "S", "planted-a", "x.py")),
    ("posix", posixpath.join("/work", "proj-old", "planted-a", "x.py")),
], ids=["windows-scratch-export", "windows-sibling-root", "posix-scratch-export",
        "posix-sibling-root"])
def test_path_outside_repository_passes(form, path, settings):
    """Breaks if this fails: a path outside the repository is read as inside, or a root that
    only begins with the guarded root's name is read as the root, so the strategist's memory
    and scratch space are refused, or a neighbouring tree is guarded in place of this one."""
    assert guard.decide(_raw("Edit", path), _root(form), settings) == PASS


@pytest.mark.parametrize("form, path, expected", [
    ("windows", ntpath.join("c:\\", "work", "proj", "planted-a", "x.py"), _not_listed("Edit")),
    ("windows", ntpath.join("C:\\", "WORK", "PROJ", "planted-a", "x.py"), _not_listed("Edit")),
    ("windows", "C:/work/proj/planted-a/x.py", _not_listed("Edit")),
    ("windows", ntpath.join(WIN_ROOT, "notes", "..", "planted-a", "x.py"), _not_listed("Edit")),
    ("posix", "/WORK/PROJ/planted-a/x.py", _not_listed("Edit")),
    ("posix", "/work/proj/notes/../planted-a/x.py", _not_listed("Edit")),
    ("windows", ntpath.join(WIN_ROOT, ".AI-CONTEXT", "PROJECT.JSON"), _settings_refused("Edit")),
    ("posix", "/work/proj/.AI-CONTEXT/project.json", _settings_refused("Edit")),
], ids=["windows-lower-drive", "windows-upper-root", "windows-forward-slashes",
        "windows-dot-dot", "posix-upper-root", "posix-dot-dot", "windows-upper-settings",
        "posix-upper-settings"])
def test_path_forms_are_normalised(form, path, expected, settings):
    """Breaks if this fails: a path form the harness sends or the file system accepts gets past
    a refusal. The dot-dot rows go through a listed folder on purpose: `notes/../planted-a` is
    listed on its face and only the normalised path shows it is not, whereas a dot-dot through
    an unlisted folder is refused either way and could not fail."""
    assert guard.decide(_raw("Edit", path), _root(form), settings) == expected


@pytest.mark.parametrize("tool", ["Read", "Bash"])
def test_strategist_non_writing_tool_passes(tool, settings):
    """Breaks if this fails: a widened matcher or a missing tool check makes the strategist
    unable to read code."""
    raw = _raw(tool, _p("windows", "planted-a", "x.py"))
    assert guard.decide(raw, WIN_ROOT, settings) == PASS


def test_strategist_notebook_on_a_listed_path_passes(settings):
    """Breaks if this fails: NotebookEdit reads the wrong field, so every strategist
    notebook edit is refused."""
    raw = _raw("NotebookEdit", _p("windows", "notes", "n.ipynb"))
    assert guard.decide(raw, WIN_ROOT, settings) == PASS


def _custom(**fields) -> bytes:
    return json.dumps({"agent_type": STRATEGIST, "tool_name": "Edit", **fields}).encode()


@pytest.mark.parametrize("raw, found", [
    (_custom(), "missing"),
    (_custom(tool_input="x"), "missing"),
    (_custom(tool_input={}), "missing"),
    (_custom(tool_input={"file_path": 5}), "not a string"),
    (_custom(tool_input={"file_path": ntpath.join("planted-a", "x.py")}), "relative"),
    (_custom(tool_input={"file_path": ""}), "relative"),
], ids=["no-tool-input", "tool-input-not-object", "no-field", "not-a-string", "relative", "empty"])
def test_strategist_unreadable_path_is_refused(raw, found, settings):
    """Breaks if this fails: a strategist edit the guard cannot place passes silently, so a
    payload change turns the guard off without a sign."""
    assert guard.decide(raw, WIN_ROOT, settings) == _unreadable("Edit", "file_path", found)


@pytest.mark.parametrize("root, path", [
    (WIN_ROOT, "/work/proj/planted-a/x.py"),
    (WIN_ROOT, "\\" + ntpath.join("work", "proj", "planted-a", "x.py")),
    (WIN_ROOT, "C:" + ntpath.join("planted-a", "x.py")),
    (POSIX_ROOT, ntpath.join(WIN_ROOT, "planted-a", "x.py")),
    (POSIX_ROOT, "planted-a/x.py"),
], ids=["posix-form-on-windows-root", "rooted-no-drive", "drive-relative",
        "windows-form-on-posix-root", "relative-on-posix-root"])
def test_path_not_absolute_in_the_roots_form_is_refused(root, path, settings):
    """Breaks if this fails: a path in the other form, or a half-absolute one, passes without
    being placed, because the guard cannot compare it with a root it can never match."""
    got = guard.decide(_raw("Edit", path), root, settings)
    assert got == _unreadable("Edit", "file_path", "relative")


@pytest.mark.parametrize("raw", [b"not json", b"\xff", b"[1, 2]", b""],
                         ids=["not-json", "invalid-utf8", "non-object", "empty"])
def test_unreadable_payload_passes(raw, settings):
    """Breaks if this fails: a malformed payload blocks, or crashes into, every agent's edits."""
    assert guard.decide(raw, WIN_ROOT, settings) == PASS


def test_root_is_this_repository():
    """Reads this repository's own location, deliberately. Breaks if this fails: the script
    resolves the wrong root, so it guards nothing or the wrong tree."""
    assert guard.ROOT.casefold() == str(REPO_ROOT).casefold()


def test_the_file_the_guard_reads_is_the_file_it_refuses(tmp_path):
    """Reads this repository's own location, deliberately. Breaks if this fails: the guard
    reads one file and protects another, so the file it reads can be edited."""
    assert guard.SETTINGS == REPO_ROOT / ".ai-context" / "project.json"
    got = guard.decide(_raw("Edit", str(guard.SETTINGS)), guard.ROOT, tmp_path / "absent.json")
    assert got == _settings_refused("Edit")


def test_this_repositorys_settings_are_enforced():
    """Reads this repository's own settings file, deliberately. Breaks if this fails: a code
    folder the real file lists, or the harness settings or an agent definition, is open to the
    strategist in this repository."""
    real = guard.load_reader().load(guard.SETTINGS).code_dirs
    assert real
    for rel in [*(d + "/x.py" for d in real), ".claude/settings.json", ".claude/agents/coder.md"]:
        raw = _raw("Edit", str(REPO_ROOT.joinpath(*rel.split("/"))))
        assert guard.decide(raw, guard.ROOT, guard.SETTINGS) == _not_listed("Edit"), rel


def test_this_repositorys_documents_pass():
    """Reads this repository's own settings file, deliberately. Breaks if this fails: this
    repository's strategist is locked out of a document its own settings list, or out of
    CLAUDE.md, the session record, a plan file or the session log."""
    real = guard.load_reader().load(guard.SETTINGS).strategist_documents
    assert real
    rels = [e + "x.md" if e.endswith("/") else e for e in real]
    rels += ["CLAUDE.md", ".ai-context/SESSION.md", "tasks/any-topic/index.md",
             "tasks/any-topic/_ai_session_id.log"]
    for rel in rels:
        raw = _raw("Edit", str(REPO_ROOT.joinpath(*rel.split("/"))))
        assert guard.decide(raw, guard.ROOT, guard.SETTINGS) == PASS, rel


def test_generic_list_is_exactly_the_documents_named():
    """Breaks if this fails: the generic list widens or narrows with the suite green, so a
    document is opened or shut to the strategist without anyone reading the change."""
    assert guard.GENERIC_DOCUMENTS == GENERIC


def test_guard_loads_the_reader_by_plain_spec_load(settings):
    """Breaks if this fails: the guard's own load of the reader crashes, so every strategist
    edit is refused (the reader carries no deferred annotations because a plain load does not
    register the module)."""
    assert guard.load_reader().load(settings).strategist_documents == ("notes/", "planted-doc.md")


def _raises(exc):
    def load(_path):
        raise exc
    return load


def _stub_load(monkeypatch, exc):
    monkeypatch.setattr(guard, "load_reader", lambda: types.SimpleNamespace(load=_raises(exc)))


def _stub_loader(monkeypatch, exc):
    def load_reader():
        raise exc
    monkeypatch.setattr(guard, "load_reader", load_reader)


@pytest.mark.parametrize("case, error", [
    ("missing-file", None),
    ("load-valueerror", "ValueError: planted"),
    ("load-recursionerror", "RecursionError: planted"),
    ("loader-filenotfound", "FileNotFoundError: planted"),
    ("loader-attributeerror", "AttributeError: planted"),
])
def test_unloadable_settings_refuse_the_strategist(case, error, tmp_path, monkeypatch):
    """Breaks if this fails: a failure to get the settings escapes as a crash instead of
    exit 2, or a listed document is allowed without the settings loading. The target is a
    generic document, so the lists must sit behind the read. What the hook does with a crash is
    unmeasured here (the guard's own docstring says the same), so the refusal is the only
    outcome this test can pin."""
    path = tmp_path / "absent.json"
    if case == "missing-file":
        error = f"ProjectSettingsError: project settings: cannot read {path}"
    elif case.startswith("load-"):
        _stub_load(monkeypatch, {"load-valueerror": ValueError("planted"),
                                 "load-recursionerror": RecursionError("planted")}[case])
    else:
        _stub_loader(monkeypatch, {"loader-filenotfound": FileNotFoundError("planted"),
                                   "loader-attributeerror": AttributeError("planted")}[case])
    raw = _raw("Edit", _p("windows", ".ai-context", "SESSION.md"))
    assert guard.decide(raw, WIN_ROOT, path) == _settings_failed("Edit", error)


@pytest.mark.parametrize("form", FORMS)
def test_outside_passes_when_settings_are_broken(form, tmp_path):
    """Breaks if this fails: the outside check moved behind the settings read, so a broken
    settings file shuts the strategist out of its memory and scratch space as well as the
    repository."""
    outside = (ntpath.join("C:\\", "export", "S", "x.md") if form == "windows"
               else posixpath.join("/export", "S", "x.md"))
    assert guard.decide(_raw("Edit", outside), _root(form), tmp_path / "absent.json") == PASS


@pytest.mark.parametrize("form", FORMS)
def test_repository_root_itself_is_refused(form, settings):
    """Breaks if this fails: the root is read as outside, because the inside check needs a
    separator after the root and the root has none."""
    assert guard.decide(_raw("Edit", _root(form)), _root(form), settings) == _not_listed("Edit")


@pytest.mark.parametrize("root, path", [
    ("C:\\", ntpath.join("C:\\", "planted-a", "x.py")),
    ("/", posixpath.join("/", "planted-a", "x.py")),
], ids=["windows-drive-root", "posix-slash-root"])
def test_repository_at_a_drive_root_guards_its_files(root, path, settings):
    """Breaks if this fails: the inside check fails open for a root that already ends in a
    separator, so a repository at a drive root or at "/" guards nothing."""
    assert guard.decide(_raw("Edit", path), root, settings) == _not_listed("Edit")


@pytest.mark.parametrize("rel, expected", [
    (".ai-context/project.json", _settings_refused("Edit")),
    (".ai-context/tools/x.py", _refused("Edit", ".ai-context/tools")),
], ids=["project.json", "tools"])
def test_by_name_refusal_wins_over_a_project_entry(rel, expected, tmp_path):
    """Breaks if this fails: a project entry that lists the development system's folder opens
    the settings file or the guard's own folder, because the by-name checks run after the
    lists instead of before them."""
    path = _plant(tmp_path / "project.json", strategist_documents=[".ai-context/"])
    got = guard.decide(_raw("Edit", _rel("windows", rel)), WIN_ROOT, path)
    assert got == expected


def test_project_entry_is_matched_as_written(tmp_path):
    """Breaks if this fails: entries are stripped or reshaped before matching, so an entry
    with a stray space opens a folder the owner did not write."""
    path = _plant(tmp_path / "project.json", strategist_documents=[" notes/", "notes /"])
    got = guard.decide(_raw("Edit", _rel("windows", "notes/x.md")), WIN_ROOT, path)
    assert got == _not_listed("Edit")


@pytest.mark.parametrize("entry", ["C:/notes/"])
def test_unusable_document_entry_refuses_the_strategist(entry, tmp_path):
    """Breaks if this fails: the guard parses the list itself, or ignores the reader's refusal
    of a bad entry, so an entry that guards the wrong place is accepted silently. The target
    is a generic document, so the refusal must come from the load."""
    path = _plant(tmp_path / "project.json", strategist_documents=[entry])
    raw = _raw("Edit", _p("windows", ".ai-context", "SESSION.md"))
    error = (f"ProjectSettingsError: project settings: {path}: 'strategist_documents[0]' "
             f"must not hold a colon, got {entry!r}")
    assert guard.decide(raw, WIN_ROOT, path) == _settings_failed("Edit", error)


def _planted_tree(tmp_path: Path, with_settings: bool = True) -> tuple[Path, Path]:
    # Resolved, because the copied guard resolves its own __file__ (a link or a short temp
    # folder name would otherwise differ).
    root = tmp_path.resolve() / "proj"
    copy = root / SCRIPT_REL
    reader = root / READER_REL
    copy.parent.mkdir(parents=True)
    reader.parent.mkdir(parents=True)
    shutil.copyfile(REPO_ROOT / SCRIPT_REL, copy)
    shutil.copyfile(REPO_ROOT / READER_REL, reader)
    if with_settings:
        (root / ".ai-context" / "project.json").write_text(json.dumps(PLANTED), encoding="utf-8")
    return root, copy


def _run(copy: Path, root: Path, agent_type: str, target: Path) -> subprocess.CompletedProcess:
    payload = {"agent_type": agent_type, "tool_name": "Edit", "tool_input": {"file_path": str(target)}}
    return subprocess.run(
        [sys.executable, str(copy)],
        input=json.dumps(payload).encode("utf-8"),
        capture_output=True,
        timeout=30,
        cwd=root,
        # The encoding is pinned because a stderr that holds a temporary path is otherwise
        # written in a host setting; the rest passes through so Python starts.
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )


def _stderr(done: subprocess.CompletedProcess) -> str:
    # Windows text-mode stderr writes the newline as CRLF; the message is what is pinned.
    return done.stderr.decode("utf-8").replace("\r\n", "\n")


def test_script_refuses_with_exit_2_and_stderr_only(tmp_path):
    """Breaks if this fails: the refusal never reaches the harness as exit 2 in the hook's own
    process form, or leaks to stdout, which the harness may read as context."""
    root, copy = _planted_tree(tmp_path)
    done = _run(copy, root, STRATEGIST, root / "planted-a" / "x.py")
    assert done.returncode == 2, done
    assert done.stdout == b"", done
    assert _stderr(done) == _not_listed("Edit")[1] + "\n", done


def test_script_passes_silently_for_a_coder(tmp_path):
    """Breaks if this fails: the script exits non-zero or prints for a non-strategist."""
    root, copy = _planted_tree(tmp_path)
    done = _run(copy, root, "coder", root / "planted-a" / "x.py")
    assert (done.returncode, done.stdout, done.stderr) == (0, b"", b""), done


def test_script_refuses_when_settings_are_missing(tmp_path):
    """Breaks if this fails: in the real process a missing settings file crashes the hook
    instead of refusing, and the exit code is not 2. The target is a generic document, so the
    lists must sit behind the read in the hook's own process form too."""
    root, copy = _planted_tree(tmp_path, with_settings=False)
    done = _run(copy, root, STRATEGIST, root / ".ai-context" / "SESSION.md")
    error = f"ProjectSettingsError: project settings: cannot read {root / '.ai-context' / 'project.json'}"
    assert done.returncode == 2, done
    assert done.stdout == b"", done
    assert _stderr(done) == _settings_failed("Edit", error)[1] + "\n", done


def pre_tool_use_entries(settings: dict) -> list[tuple[list[str], object, object]]:
    """(matcher alternatives, type, command) of every PreToolUse entry. Raises
    AttributeError or TypeError on a shape it cannot read, never guesses one."""
    found = []
    for group in settings.get("hooks", {}).get("PreToolUse", []):
        alternatives = group.get("matcher", "").split("|")
        for entry in group.get("hooks", []):
            found.append((alternatives, entry.get("type"), entry.get("command")))
    return found


def guard_wiring_errors(settings: dict, interpreter: str) -> list[str]:
    """Pure over a parsed settings dict, so synthetic inputs exercise every clause. The
    command is `<interpreter> <script>`, the interpreter being the project settings' own."""
    command = f"{interpreter} {SCRIPT_REL}"
    try:
        found = pre_tool_use_entries(settings)
    except (AttributeError, TypeError) as exc:
        return [
            f"hooks.PreToolUse could not be read ({type(exc).__name__}: {exc}); "
            f"hooks found: {settings.get('hooks')!r}"
        ]
    missing = [
        f"PreToolUse command {command!r} does not run on {tool!r}"
        for tool in TOOLS
        if not any(
            tool in alternatives and kind == "command" and text == command
            for alternatives, kind, text in found
        )
    ]
    if missing:
        missing.append(
            "PreToolUse entries found (matcher alternatives, type, command): " + repr(found)
        )
    return missing


def _good() -> dict:
    return {
        "agent": STRATEGIST,
        "hooks": {
            "SessionStart": [{
                "matcher": "startup|clear|compact",
                "hooks": [{"type": "command", "command": "cat x", "timeout": 5}],
            }],
            "PreToolUse": [{
                "matcher": "|".join(TOOLS),
                "hooks": [{"type": "command", "command": COMMAND, "timeout": 5}],
            }],
        },
    }


def _not_run(tools=TOOLS) -> list[str]:
    return [f"PreToolUse command {COMMAND!r} does not run on {t!r}" for t in tools]


def test_real_settings_wire_the_guard():
    """Breaks if this fails: `.claude/settings.json` no longer runs the guard on one of the
    three tools, or runs it under an interpreter other than the project settings name, and the
    second layer is gone without a sign. Reads this repository's own settings and
    `.claude/settings.json` deliberately."""
    settings = json.loads((REPO_ROOT / SETTINGS_REL).read_text(encoding="utf-8"))
    interpreter = guard.load_reader().load(guard.SETTINGS).interpreter
    errors = guard_wiring_errors(settings, interpreter)
    assert not errors, errors


def test_another_interpreter_turns_the_real_wiring_red(settings):
    """Breaks if this fails: the wiring check holds the real file to a written-in interpreter,
    or accepts this repository's command beside the project's, so a project that starts Python
    another way gets a green test over a hook that does not run. Reads
    `.claude/settings.json` deliberately; the planted settings name an invented interpreter."""
    real = json.loads((REPO_ROOT / SETTINGS_REL).read_text(encoding="utf-8"))
    planted = guard.load_reader().load(settings).interpreter
    assert guard_wiring_errors(real, planted) == _not_run() + [
        "PreToolUse entries found (matcher alternatives, type, command): "
        + repr(pre_tool_use_entries(real))
    ]


def test_correct_wiring_is_accepted():
    """Breaks if this fails: the validator rejects the right settings, so the real file can
    never pass."""
    assert guard_wiring_errors(_good(), PLANTED["interpreter"]) == []


@pytest.mark.parametrize("tool", TOOLS)
def test_each_tool_is_required_on_its_own(tool):
    """Breaks if this fails: one matched tool hides another's removal."""
    settings = _good()
    settings["hooks"]["PreToolUse"][0]["matcher"] = "|".join(t for t in TOOLS if t != tool)
    errors = guard_wiring_errors(settings, PLANTED["interpreter"])
    assert errors[:-1] == _not_run((tool,))
    assert errors[-1].startswith("PreToolUse entries found")


@pytest.mark.parametrize("field, value", [
    ("command", COMMAND + " --off"),
    ("type", "prompt"),
], ids=["longer-command", "other-type"])
def test_entry_that_is_not_the_command_is_reported(field, value):
    """Breaks if this fails: a different or extended command, or a non-command entry, reads
    as configured."""
    settings = _good()
    settings["hooks"]["PreToolUse"][0]["hooks"][0][field] = value
    errors = guard_wiring_errors(settings, PLANTED["interpreter"])
    assert errors[:-1] == _not_run()
    assert errors[-1].startswith("PreToolUse entries found")


def test_matcher_is_split_not_searched():
    """Breaks if this fails: `Edits` is read as covering `Edit`."""
    settings = _good()
    settings["hooks"]["PreToolUse"][0]["matcher"] = "Edits|Write|NotebookEdit"
    errors = guard_wiring_errors(settings, PLANTED["interpreter"])
    assert errors[:-1] == _not_run(("Edit",))
    assert errors[-1].startswith("PreToolUse entries found")


def test_entry_under_another_event_does_not_count():
    """Breaks if this fails: a hook that runs after the edit, when it can no longer refuse,
    reads as the guard."""
    settings = _good()
    settings["hooks"]["PostToolUse"] = settings["hooks"].pop("PreToolUse")
    errors = guard_wiring_errors(settings, PLANTED["interpreter"])
    assert errors[:-1] == _not_run()
    assert errors[-1].startswith("PreToolUse entries found")


def test_added_hooks_pass():
    """Breaks if this fails: the check became equality, so the next probe or hook turns the
    suite red although nothing this system relies on was removed."""
    settings = _good()
    probe = {"type": "command", "command": "python probe.py", "timeout": 5}
    pre = settings["hooks"]["PreToolUse"]
    pre[0]["hooks"].insert(0, probe)
    pre.append({"matcher": "Bash", "hooks": [probe]})
    settings["hooks"]["PostToolUse"] = [{"matcher": "Edit", "hooks": [probe]}]
    assert guard_wiring_errors(settings, PLANTED["interpreter"]) == []


def test_unreadable_shape_is_reported_not_raised():
    """Breaks if this fails: a hand edit in the wrong shape surfaces as a traceback instead
    of a message naming PreToolUse and what was found there."""
    for hooks in (
        ["PreToolUse"],
        {"PreToolUse": "cat"},
        {"PreToolUse": None},
        {"PreToolUse": [{"matcher": ["Edit"], "hooks": []}]},
        {"PreToolUse": [{"matcher": "Edit|Write|NotebookEdit", "hooks": "cat"}]},
    ):
        errors = guard_wiring_errors({"hooks": hooks}, PLANTED["interpreter"])
        assert len(errors) == 1, (hooks, errors)
        assert errors[0].startswith("hooks.PreToolUse could not be read"), (hooks, errors)


def code_dirs_errors(claude_text: str, code_dirs) -> list[str]:
    """Pure over CLAUDE.md's text and the settings' code directories, so invented text exercises
    every clause. Exactly one line in the file must start with the label; its backtick spans, each
    minus one trailing slash, are the directories it lists. The line and the key are held
    together so an edit of either alone is named."""
    lines = [l for l in claude_text.splitlines() if l.startswith(CODE_DIRS_LABEL)]
    if len(lines) != 1:
        return [
            f'CLAUDE.md, "Project parameters": expected one line starting {CODE_DIRS_LABEL!r}, '
            f"found {len(lines)}"
        ]
    listed = [span.removesuffix("/") for span in lines[0].split("`")[1::2]]
    errors = [
        f"code directory {d!r} is in .ai-context/project.json but not on CLAUDE.md's code "
        "directories line"
        for d in code_dirs
        if d not in listed
    ]
    errors += [
        f"code directory {d!r} is on CLAUDE.md's code directories line but not in "
        ".ai-context/project.json"
        for d in listed
        if d not in code_dirs
    ]
    if errors:
        errors.append("CLAUDE.md's code directories line, as read: " + repr(lines[0]))
    return errors


def test_code_dirs_match_claude_md_project_parameters():
    """Reads this repository's own CLAUDE.md and settings file, deliberately. Breaks if this
    fails: the code folder list was changed in one file and not the other, so a folder can stop
    being listed with the suite green, or the CLAUDE.md line was reshaped. The code folders are
    still read by the reference test and the three-file rule, so they stay held together."""
    text = (REPO_ROOT / CLAUDE_REL).read_text(encoding="utf-8")
    real = guard.load_reader().load(guard.SETTINGS).code_dirs
    errors = code_dirs_errors(text, real)
    assert not errors, errors


def _parameters(*lines: str) -> str:
    # The roadmap line puts a backtick span on another line, which must not be read.
    return (
        "# P\n\n## Project parameters\n\n- **The roadmap:** `notes/map.html`.\n"
        + "".join(l + "\n" for l in lines)
        + "\n## Read order\n"
    )


LINE = CODE_DIRS_LABEL + "`planted-a/` and `planted-b/nested/`."
_AS_READ = "CLAUDE.md's code directories line, as read: "
_COUNT = 'CLAUDE.md, "Project parameters": expected one line starting \'- **The code directories:** \', found '


@pytest.mark.parametrize("text, code_dirs, expected", [
    (_parameters(LINE), PLANTED["code_dirs"], []),
    (
        _parameters(CODE_DIRS_LABEL + "`planted-a/`."),
        PLANTED["code_dirs"],
        [
            "code directory 'planted-b/nested' is in .ai-context/project.json but not on "
            "CLAUDE.md's code directories line",
            _AS_READ + "'- **The code directories:** `planted-a/`.'",
        ],
    ),
    (
        _parameters(LINE),
        ["planted-a"],
        [
            "code directory 'planted-b/nested' is on CLAUDE.md's code directories line but not "
            "in .ai-context/project.json",
            _AS_READ + "'- **The code directories:** `planted-a/` and `planted-b/nested/`.'",
        ],
    ),
    (_parameters(), PLANTED["code_dirs"], [_COUNT + "0"]),
    (_parameters(LINE, LINE), PLANTED["code_dirs"], [_COUNT + "2"]),
    (_parameters("See " + LINE), PLANTED["code_dirs"], [_COUNT + "0"]),
], ids=["match", "missing-from-line", "missing-from-settings", "no-line", "two-lines",
        "label-mid-line"])
def test_code_dirs_errors(text, code_dirs, expected):
    """Breaks if this fails: the checker accepts a one-sided list, a missing or duplicated line,
    or rejects a matching pair, so the real test proves nothing. The mid-line row breaks if the
    label is searched for anywhere in a line instead of required at its start, so a prose line
    quoting the label is read as the list."""
    assert code_dirs_errors(text, code_dirs) == expected


def document_overlap_errors(documents, code_dirs) -> list[str]:
    """Pure over the project's document entries and code folders. An entry overlaps a folder
    when, split on "/" without a trailing slash and casefolded, either is a run of whole
    segments at the start of the other. The folders include the development system's own
    (.ai-context, .claude, tasks), so a project cannot widen them through its own list."""
    def segments(path: str) -> list[str]:
        return path.removesuffix("/").casefold().split("/")

    errors = []
    for entry in documents:
        e = segments(entry)
        for folder in [*code_dirs, ".ai-context", ".claude", "tasks"]:
            f = segments(folder)
            lies_under = e[:len(f)] == f
            contains = f[:len(e)] == e
            if lies_under or contains:
                errors.append(f"strategist_documents entry {entry!r} overlaps {folder!r}")
    return errors


@pytest.mark.parametrize("documents, expected", [
    (["planted-a/"], ["strategist_documents entry 'planted-a/' overlaps 'planted-a'"]),
    (["planted-a/sub/"], ["strategist_documents entry 'planted-a/sub/' overlaps 'planted-a'"]),
    (["planted-b/"], ["strategist_documents entry 'planted-b/' overlaps 'planted-b/nested'"]),
    (["planted-a/x.md"], ["strategist_documents entry 'planted-a/x.md' overlaps 'planted-a'"]),
    ([".claude/agents/"], ["strategist_documents entry '.claude/agents/' overlaps '.claude'"]),
    (["PLANTED-A/"], ["strategist_documents entry 'PLANTED-A/' overlaps 'planted-a'"]),
    (["planted-a-old/"], []),
    (["notes/", "README.md"], []),
], ids=["planted-a/", "planted-a/sub/", "planted-b/", "planted-a/x.md", ".claude/agents/",
        "PLANTED-A/", "planted-a-old/", "clean-notes-and-readme"])
def test_document_overlap_errors(documents, expected):
    """Breaks if this fails: the check misses an entry that names, lies under or contains a code
    folder or a development-system folder, or flags a sibling whose name merely begins with a
    folder's, so a list that opens code goes unnamed or a good list is rejected."""
    assert document_overlap_errors(documents, PLANTED["code_dirs"]) == expected


def test_project_documents_open_no_code_or_rules_folder():
    """Reads this repository's own settings file, deliberately. Breaks if this fails: this
    repository's document list opens a code folder or one of the development system's folders
    to the strategist, which the guard itself no longer checks."""
    settings = guard.load_reader().load(guard.SETTINGS)
    assert document_overlap_errors(settings.strategist_documents, settings.code_dirs) == []


@pytest.mark.parametrize("root, path, expected", [
    (POSIX_ROOT, "/" + _p("posix", "planted-a", "x.py"), _not_listed("Edit")),
    (POSIX_ROOT, "/" + _p("posix", ".ai-context", "project.json"), _settings_refused("Edit")),
    (POSIX_ROOT, "/" + _p("posix", ".ai-context", "tools", "x.py"), _refused("Edit", ".ai-context/tools")),
    ("/" + POSIX_ROOT, _p("posix", "planted-a", "x.py"), _not_listed("Edit")),
    (POSIX_ROOT, "//" + _p("posix", "planted-a", "x.py"), _not_listed("Edit")),
    (POSIX_ROOT, "//" + _p("posix", ".ai-context", "project.json"), _settings_refused("Edit")),
    (POSIX_ROOT, "//" + _p("posix", ".ai-context", "tools", "x.py"), _refused("Edit", ".ai-context/tools")),
    (POSIX_ROOT, "/" + _p("posix", "notes", "x.md"), PASS),
    ("/" + POSIX_ROOT, _p("posix", ".ai-context", "project.json"), _settings_refused("Edit")),
    ("/" + POSIX_ROOT, _p("posix", ".ai-context", "tools", "x.py"), _refused("Edit", ".ai-context/tools")),
    ("/" + POSIX_ROOT, _p("posix", "notes", "x.md"), PASS),
], ids=["two-code-dir", "two-settings", "two-tools", "two-root", "three-code-dir",
        "three-settings", "three-tools", "two-listed", "two-root-settings", "two-root-tools",
        "two-root-listed"])
def test_posix_leading_slashes_are_read_as_one(root, path, expected, settings):
    """Breaks if this fails: on a POSIX root, a path or root written with two leading slashes,
    which Linux and macOS open as one, gets past the refusal of an unlisted folder, the guard's
    own folder or the settings file, or is shut out of a listed one. The root-side rows break
    if the root of a by-name check or of the inside check loses the collapse the path side has.
    The three-slash rows pin that three slashes behave as they do now; the listed row pins that
    two slashes are read as a path and not refused as unreadable."""
    assert guard.decide(_raw("Edit", path), root, settings) == expected
