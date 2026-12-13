"""Install: what it copies, what it refuses, and what it leaves behind when it fails.

`template.py install` copies the template into a project once. It promises that it never
overwrites a project's own file, that every refusal leaves the target exactly as it was (the
target's `.git` folder included), that the marker saying "installed" is written last and only
after the result is checked, and that a failed install cannot be run again as an install. Each
promise is only as good as the script's refusals, so every refusal here compares a byte-for-byte
snapshot of the whole target before and after, and every failed check must fail alone, or a check
that did nothing would go unseen behind another one's exit code.

Every target is built under `tmp_path` with a local `git init`; nothing reads the network, this
repository's own git state or a real project. An autouse fixture clears every inherited `GIT_`
variable, points git at an empty config and an empty per-user folder (`XDG_CONFIG_HOME`) and stops
it looking for a repository above the temporary folder, so no case is decided by the machine's git
configuration, its global ignore file or an enclosing repository.

The last group pins the classification rules the manifest tests left open (a look-alike folder, a
nested path, a path in two classes, the walk's order, the manifest's layout, a lone carriage
return), because install is the first code that acts on that classification.

This file belongs to the template repository only (its name starts `test_template_`, which the
not-shipped rule covers): it installs into folders it builds itself and never into a project.
"""
import copy
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / ".ai-context" / "tools" / "template" / "template.py"

_spec = importlib.util.spec_from_file_location("template_install_test_subject", SCRIPT)
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

PY = ".venv/Scripts/python.exe"
CHECKS = ("_check_files", "_check_settings", "_check_project", "_check_interpreter")
LOOP = ".ai-context/loop.md"
CODER = ".claude/agents/coder.md"
# Read from the template's own ignore file, so a line added there needs no change here.
TEMPLATE_PATTERNS = [
    line.strip()
    for line in (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.strip().startswith("#")
]


def _clear_git_environment(monkeypatch):
    """Delete every `GIT_` name in the environment, whatever it is: git's own list of
    repository-local variables has fifteen names, and `GIT_CONFIG_KEY_<n>` is numbered, so no
    fixed list can be complete."""
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def _isolated_git(tmp_path, tmp_path_factory, monkeypatch):
    """No ambient git configuration, no enclosing repository, no inherited git variable and no
    per-user git folder may decide a case: a fixture that read them would pass on one machine and
    fail on another. Every `GIT_` name is cleared first, then the three this fixture needs are
    set; the order matters, or the clearing would undo them. `XDG_CONFIG_HOME` names an empty
    folder, because git reads `git/ignore` there (or under `~/.config`) even with a global config
    set. The empty config lives outside `tmp_path`, which a case may walk as a tree of its own."""
    _clear_git_environment(monkeypatch)
    config = tmp_path_factory.mktemp("gitconfig") / "empty.gitconfig"
    config.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("xdg")))


# ---- helpers ----------------------------------------------------------------


def _git(path, *args):
    return subprocess.run(
        ["git", "-C", str(path), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _bytes(data):
    return data.encode("utf-8") if isinstance(data, str) else data


def _put(root, rel, data):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_bytes(data))
    return path


def _make_repo(tmp_path, files=None, name="proj"):
    """A git work tree at `tmp_path/name` whose `.venv/` is excluded, holding `files` in one
    commit (none if there are no files)."""
    path = tmp_path / name
    path.mkdir()
    _git(path, "init")
    _put(path, ".git/info/exclude", ".venv/\n")
    if files:
        for rel, data in files.items():
            _put(path, rel, data)
        _git(path, "add", "--", *files)
        _git(path, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
             "commit", "-m", "fixture")
    return path


def _add_interpreter(path, rel=PY):
    _put(path, rel, b"")


def _snapshot(target):
    """Every file under the target, `.git` included, as path to bytes; folders map to None."""
    target = Path(target)
    snap = {}
    for path in sorted(target.rglob("*")):
        rel = path.relative_to(target).as_posix()
        snap[rel] = path.read_bytes() if path.is_file() else None
    return snap


def _install(target, root=REPO):
    return T.main(["install", str(target)], root=root)


def _project_json(interpreter):
    return json.dumps(
        {
            "code_dirs": ["src"],
            "interpreter": interpreter,
            "approver": "Owner",
            "invariants_heading": "## Invariants",
            "strategist_documents": [],
        },
        indent=2,
    ) + "\n"


def _template_settings():
    return json.loads((REPO / T.SETTINGS).read_bytes())


def _template_copy(tmp_path):
    """A copy of the template's tree, so a case can edit the template without touching it."""
    dest = tmp_path / "template"
    for rel in T.walk(REPO):
        _put(dest, rel, (REPO / rel).read_bytes())
    return dest


def _sha(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _seed_source(rel):
    """Where install reads a seed from: the open-work, session-record and ideas-log seeds from
    their empty forms, the rest from the template's working copy. Hard-coded here so a wrong
    mapping in the script fails a test."""
    return {
        ".ai-context/open-work.md": ".ai-context/tools/template/open-work-seed.md",
        ".ai-context/SESSION.md": ".ai-context/tools/template/session-seed.md",
        ".ai-context/ideas/log.md": ".ai-context/tools/template/ideas-log-seed.md",
    }.get(rel, rel)


# ---- success ----------------------------------------------------------------


def test_install_into_an_empty_repository(tmp_path, capsys):
    """Breaks if install does not create `.ai-context/` in a target that has none, skips a file
    class, writes a not-shipped file into a project, or writes anything but the template's bytes
    (the open-work, session-record
    and ideas-log seeds' being their empty forms)."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)

    rc = _install(target)
    out = capsys.readouterr()

    assert rc == 0, out.err
    recorded = json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    for rel, entry in recorded["files"].items():
        assert T.file_sha256(target / rel) == entry["sha256"], rel
    for rel in T.SEEDS:
        assert (target / rel).read_bytes() == (REPO / _seed_source(rel)).read_bytes(), rel
    assert (target / T.SETTINGS).read_bytes() == (
        json.dumps(_template_settings(), indent=2) + "\n"
    ).encode("utf-8")
    assert TEMPLATE_PATTERNS
    assert (target / T.GITIGNORE).read_bytes() == "".join(
        p + "\n" for p in TEMPLATE_PATTERNS
    ).encode("utf-8")
    written = json.loads((target / T.RECORD).read_text(encoding="utf-8"))
    assert written.pop("added")
    assert written == json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    assert (target / T.MARKER).read_bytes() == (T.VERSION + "\n").encode("utf-8")
    for rel in ("README.md", "LICENSE", T.TEMPLATE_SCRIPT):
        assert not (target / rel).exists(), rel
    assert list((target / "tests").glob("test_template_*")) == []
    assert f"{PY} -m pytest" in out.out


def test_a_fresh_install_starts_with_an_empty_open_work_list(tmp_path, capsys):
    """Breaks if install copies the template's own open-work list, rows and closed rows included,
    into a new project (whose reference check then fails on rows citing files it never received),
    or if the empty form drifts from the list's headings and tables."""
    copy_root = _template_copy(tmp_path)
    working = copy_root / ".ai-context" / "open-work.md"
    text = working.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    first_separator = next(i for i, line in enumerate(lines) if line.startswith("|--"))
    lines.insert(first_separator + 1, "| 999 | planted | `.ai-context/planted.md` | none |")
    closed = lines.index("## Closed rows")
    first_text = next(i for i in range(closed + 1, len(lines)) if lines[i].strip())
    lines.insert(first_text, "- 998: planted closed row")
    working.write_bytes(eol.join(lines).encode("utf-8"))
    target = _make_repo(tmp_path)
    _add_interpreter(target)

    rc = _install(target, root=copy_root)

    assert rc == 0, capsys.readouterr().err
    row = re.compile(r"^\|\s*\d+\s*\|")

    def structure(body):
        return [
            line
            for line in body.splitlines()
            if line.startswith("#") or (line.startswith("|") and not row.match(line))
        ]

    installed = (target / ".ai-context" / "open-work.md").read_text(encoding="utf-8")
    assert [line for line in installed.splitlines() if row.match(line)] == []
    assert structure(installed) == structure(working.read_text(encoding="utf-8"))
    after = installed.splitlines()
    tail = after[after.index("## Closed rows") + 1 :]
    assert [line for line in tail if line.strip()] == ["None yet."]


def test_a_fresh_install_starts_with_an_empty_session_record(tmp_path, capsys, monkeypatch):
    """Breaks if install copies the template's own session record into a new project (which is
    then told of another project's plans, host and suite count, and whose record check passes or
    fails with the template's record at the commit installed from), or if the empty form carries
    a row or fails the installed project's own record check."""
    copy_root = _template_copy(tmp_path)
    working = copy_root / ".ai-context" / "SESSION.md"
    text = working.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    # Each anchor is a line the record schema requires, so the planting does not depend on what
    # the template's record holds on a given day.
    lines.insert(
        lines.index("## Repo") + 1, "Branch: planted   Suite: 999 passed at 0000000, by planted"
    )
    plans = lines.index("## Active plans")
    separator = next(i for i in range(plans, len(lines)) if lines[i].startswith("|:--"))
    lines.insert(
        separator + 1,
        "| planted-topic | PLANTED-HOST | m01s01 \u2014 kickoff owed | Planted. | 2026-01-01 00:00 |",
    )
    lines.insert(lines.index("## Open (not tied to one plan)") + 1, "Parked: planted work")
    working.write_bytes(eol.join(lines).encode("utf-8"))
    target = _make_repo(tmp_path)
    _add_interpreter(target)

    rc = _install(target, root=copy_root)

    assert rc == 0, capsys.readouterr().err
    installed = (target / ".ai-context" / "SESSION.md").read_text(encoding="utf-8")

    def section(body, heading):
        rows = body.splitlines()
        rest = rows[rows.index(heading) + 1 :]
        end = next((i for i, line in enumerate(rest) if line.startswith("#")), len(rest))
        return rest[:end]

    assert [line for line in installed.splitlines() if "planted" in line.lower()] == []
    plan_table = [line for line in section(installed, "## Active plans") if line.startswith("|")]
    assert plan_table[2:] == []
    assessments = [line for line in section(installed, "## Active assessments") if line.strip()]
    assert assessments == ["None."]
    spec = importlib.util.spec_from_file_location(
        "installed_test_session_record_schema",
        target / "tests" / "test_session_record_schema.py",
    )
    module = importlib.util.module_from_spec(spec)
    # The module's dataclasses need to find it by name; monkeypatch removes the entry afterwards.
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    schema = module.parse_schema(
        module.README.read_text(encoding="utf-8"),
        module.PLAN_TEMPLATE.read_text(encoding="utf-8"),
        module.CHECKPOINT.read_text(encoding="utf-8"),
    )
    assert schema.problems == []
    assert [str(v) for v in module.violations(installed, schema)] == []


def test_a_fresh_install_starts_with_an_empty_ideas_log(tmp_path, capsys):
    """Breaks if install copies the template's own ideas log, index rows or entries, into a new
    project (whose first idea would then be numbered after the template's), or if the empty form
    drifts from the log's headings and index table."""
    copy_root = _template_copy(tmp_path)
    working = copy_root / ".ai-context" / "ideas" / "log.md"
    text = working.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    if lines[-1] == "":
        lines.pop()
    separator = next(i for i, line in enumerate(lines) if line.startswith("|:--"))
    lines.insert(separator + 1, "| 999 | planted idea | open | not triaged | \u2014 | \u2014 |")
    lines.extend(["## 999 \u00b7 planted idea", "**Raised:** planted."])
    working.write_bytes((eol.join(lines) + eol).encode("utf-8"))
    target = _make_repo(tmp_path)
    _add_interpreter(target)

    rc = _install(target, root=copy_root)

    assert rc == 0, capsys.readouterr().err
    row = re.compile(r"^\|\s*\d+\s*\|")
    entry = re.compile(r"^## \d+ \u00b7 ")

    def structure(body):
        return [
            line
            for line in body.splitlines()
            if (line.startswith("#") and not entry.match(line))
            or (line.startswith("|") and not row.match(line))
        ]

    installed = (target / ".ai-context" / "ideas" / "log.md").read_text(encoding="utf-8")
    assert [line for line in installed.splitlines() if row.match(line)] == []
    assert [line for line in installed.splitlines() if entry.match(line)] == []
    assert structure(installed) == structure(working.read_text(encoding="utf-8"))


def test_an_installed_project_passes_the_approved_tools_naming_test(tmp_path, capsys):
    """Breaks if a fresh install's own suite fails test H. Install records each seed it copied,
    and `APPROVED.md` is a seed (D3), so every project that had no approved-tools list of its own
    holds a record that names it. Without `.ai-context/manifest.json` on H's whitelist that
    project's first run fails, and the adopter is tempted to edit the record, which blinds
    update's local-edit stop. The check runs on the installed copy, which is what the adopter's
    suite runs, and it is not put in `sys.modules`: a second `test_approved_tools` would shadow
    the template's own. The cost of the entry is that H no longer reads the record; nothing but
    the seeds writes the list's name there."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    record = json.loads((target / T.RECORD).read_text(encoding="utf-8"))
    assert ".ai-context/tools/APPROVED.md" in record["added"]["seeds"]
    spec = importlib.util.spec_from_file_location(
        "installed_test_approved_tools", target / "tests" / "test_approved_tools.py"
    )
    installed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installed)
    assert installed.reference_errors(target) == []


EXISTING_SETTINGS = {
    "env": {"MY_KEY": "1"},
    "hooks": {
        "SessionStart": [
            {"matcher": "startup", "hooks": [{"type": "command", "command": "echo hi"}]}
        ]
    },
    "permissions": {"allow": ["Bash(ls)"], "deny": ["SendMessage"]},
}

EXPECTED_MERGED = {
    "agent": "architecture-strategist",
    "env": {
        "MY_KEY": "1",
        "DISABLE_TELEMETRY": "1",
        "DISABLE_ERROR_REPORTING": "1",
        "CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1",
        "DISABLE_NON_ESSENTIAL_MODEL_CALLS": "1",
    },
    "hooks": {
        "SessionStart": [
            {"matcher": "startup", "hooks": [{"type": "command", "command": "echo hi"}]},
            {
                "matcher": "startup|clear|compact|resume",
                "hooks": [
                    {"type": "command", "command": "cat .ai-context/SESSION.md", "timeout": 5},
                    {
                        "type": "command",
                        "command": ".venv/bin/python .ai-context/tools/session-start/"
                        "session_start.py",
                        "timeout": 10,
                    },
                ],
            },
        ],
        "PreToolUse": [
            {
                "matcher": "Edit|Write|NotebookEdit",
                "hooks": [
                    {
                        "type": "command",
                        "command": ".venv/bin/python .ai-context/tools/strategist-edit-guard/"
                        "strategist_edit_guard.py",
                        "timeout": 5,
                    }
                ],
            }
        ],
    },
    "permissions": {
        "allow": [
            "Bash(ls)",
            "Bash(.venv/bin/python .ai-context/tools/start-up/inventory.py)",
            "Bash(.venv/bin/python .ai-context/tools/start-up/write_settings.py)",
            "Bash(.venv/bin/python .ai-context/tools/run-suite/run_suite.py)",
            "Bash(.venv/bin/python .ai-context/tools/cost-summary/cost_summary.py summary tasks/*)",
        ],
        "deny": [
            "SendMessage",
            "Bash(git add -A)",
            "Bash(git add -A *)",
            "Bash(git stash)",
            "Bash(git stash *)",
            "Bash(git push)",
            "Bash(git push *)",
        ],
    },
}


def test_install_into_an_existing_project(tmp_path, capsys):
    """Breaks if install overwrites a seed the project has, drops an entry of the project's own
    settings, duplicates a deny entry, touches `allow` except to append the rules of the rows it
    grants with the list seed, written with the project's interpreter, leaves the template's
    interpreter in a hook of a project that names another, or appends a pattern the project's
    ignore file holds."""
    own = {
        "CLAUDE.md": "own claude\n",
        "tests/test_own.py": "def test_own():\n    pass\n",
        "pytest.ini": "[pytest]\n",
        T.PROJECT: _project_json(".venv/bin/python"),
        T.GITIGNORE: "# own comment\n.venv/\n",
        T.SETTINGS: json.dumps(EXISTING_SETTINGS, indent=2) + "\n",
    }
    target = _make_repo(tmp_path, own)
    _add_interpreter(target, ".venv/bin/python")
    before = {rel: (target / rel).read_bytes() for rel in own}

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    assert json.loads((target / T.SETTINGS).read_bytes()) == EXPECTED_MERGED
    for rel in ("CLAUDE.md", "pytest.ini", T.PROJECT, "tests/test_own.py"):
        assert (target / rel).read_bytes() == before[rel], rel
    assert (target / T.GITIGNORE).read_bytes() == b"# own comment\n.venv/\n" + "".join(
        p + "\n" for p in TEMPLATE_PATTERNS if p != ".venv/"
    ).encode("utf-8")
    assert (target / T.MARKER).exists()


def test_the_marker_is_written_last(tmp_path, monkeypatch):
    """Breaks if the marker is written before the four checks, or before any other file: a marker
    that exists while the install is unchecked tells the owner a broken install is finished."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    events = []
    real_write = T._write_file

    def logged_write(tgt, rel, data):
        events.append(("write", rel))
        real_write(tgt, rel, data)

    monkeypatch.setattr(T, "_write_file", logged_write)
    for name in CHECKS:
        def logged(*args, _name=name, _real=getattr(T, name)):
            events.append(("check", _name))
            return _real(*args)
        monkeypatch.setattr(T, name, logged)

    assert _install(target) == 0
    assert events[-1] == ("write", T.MARKER)
    assert events.count(("write", T.MARKER)) == 1
    last_check = max(i for i, event in enumerate(events) if event[0] == "check")
    assert last_check < len(events) - 1
    assert sorted(name for kind, name in events if kind == "check") == sorted(CHECKS)


@pytest.mark.parametrize("flip", ["other line endings", "same bytes"])
def test_an_identical_managed_file_is_not_a_collision(tmp_path, flip, capsys):
    """Breaks if a file the project already holds with the template's content (or content that
    differs only in line endings, which the checksum treats as the same) is called a collision, or
    is rewritten: a Windows checkout and a Linux one would then refuse each other's installs."""
    template = (REPO / LOOP).read_bytes()
    if flip == "same bytes":
        data = template
    elif b"\r\n" in template:
        data = template.replace(b"\r\n", b"\n")
    else:
        data = template.replace(b"\n", b"\r\n")
    if flip != "same bytes":
        assert data != template
    target = _make_repo(tmp_path, {LOOP: data})
    _add_interpreter(target)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    assert (target / LOOP).read_bytes() == data


def test_merged_settings_are_not_rewritten(tmp_path, capsys):
    """Breaks if install rewrites a settings file that already holds everything: the project's own
    layout would change under it and the owner would commit a diff that means nothing."""
    own = _template_settings()
    own = {key: own[key] for key in reversed(list(own))}
    own["statusLine"] = {"type": "command", "command": "echo own"}
    text = json.dumps(own, indent=4)
    target = _make_repo(tmp_path, {T.SETTINGS: text})
    _add_interpreter(target)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    assert (target / T.SETTINGS).read_bytes() == text.encode("utf-8")


HOOK = {"type": "command", "command": "c"}
TEMPLATE_HOOKS = {"hooks": {"E": [{"matcher": "m", "hooks": [HOOK]}]}}


@pytest.mark.parametrize(
    ("event", "matcher", "added"),
    [("E", "m", False), ("E", "other", True), ("F", "m", True)],
    ids=["same event and matcher", "other matcher", "other event"],
)
def test_a_hook_command_is_matched_by_event_and_matcher(event, matcher, added):
    """Breaks if a command counts as present under another matcher or another event (the hook
    would then never be installed where it fires), or is added again where it is present."""
    target = {"hooks": {event: [{"matcher": matcher, "hooks": [HOOK]}]}}
    target_before = copy.deepcopy(target)
    template_before = copy.deepcopy(TEMPLATE_HOOKS)

    merged, conflicts = T.merge_settings(target, TEMPLATE_HOOKS)

    assert conflicts == []
    if added:
        groups = merged["hooks"]["E"]
        assert {"matcher": "m", "hooks": [HOOK]} in groups
        assert len(groups) == (2 if event == "E" else 1)
    else:
        assert merged == target_before
    assert target == target_before
    assert TEMPLATE_HOOKS == template_before


def test_the_interpreter_is_substituted_without_target_settings(tmp_path, capsys):
    """Breaks if a project with its own interpreter but no settings file gets hooks that start
    the template's interpreter: every hook would fail to start in that project."""
    target = _make_repo(tmp_path, {T.PROJECT: _project_json(".venv/bin/python")})
    _add_interpreter(target, ".venv/bin/python")

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    written = json.loads((target / T.SETTINGS).read_bytes())
    commands = [
        hook["command"]
        for groups in written["hooks"].values()
        for group in groups
        for hook in group["hooks"]
    ]
    assert commands
    for command in commands:
        assert command == "cat .ai-context/SESSION.md" or command.startswith(
            ".venv/bin/python "
        ), command


@pytest.mark.parametrize(
    ("target_text", "expected"),
    [
        ("", "A/\nB/\n"),
        ("own\nA/", "own\nA/\nB/\n"),
        ("# mine\r\nA/\r\n", "# mine\r\nA/\r\nB/\n"),
    ],
    ids=["absent file", "no trailing newline", "CRLF lines and an own comment"],
)
def test_the_gitignore_merge(target_text, expected):
    """Breaks if a template comment is appended (it would sit in a project with none of its
    patterns beside it), a CRLF line is not seen as present, an appended pattern is joined to the
    project's last line, or a line is removed or edited."""
    template_text = "# a note\nA/\n\nB/\n"
    assert T.merge_gitignore(target_text, template_text) == expected


def _bin_with(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "fakepy.exe"
    fake.write_bytes(b"")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])


def test_a_bare_interpreter_is_found_on_the_path(tmp_path, monkeypatch, capsys):
    """Breaks if an interpreter written as a bare command, which no file in the project holds, is
    refused: a project whose hooks start `python` would never finish an install."""
    _bin_with(tmp_path, monkeypatch)
    target = _make_repo(tmp_path, {T.PROJECT: _project_json("fakepy")})

    assert _install(target) == 0, capsys.readouterr().err


def test_an_interpreter_of_several_words(tmp_path, monkeypatch, capsys):
    """Breaks if the whole interpreter text is looked up as one name: a command with an argument
    (`py -3`) names no file and no command, and the install would fail for every such project."""
    _bin_with(tmp_path, monkeypatch)
    target = _make_repo(tmp_path, {T.PROJECT: _project_json("fakepy -3")})

    assert _install(target) == 0, capsys.readouterr().err


def test_a_relative_interpreter_resolves_against_the_target(tmp_path, monkeypatch, capsys):
    """Breaks if a relative interpreter is looked up from the current directory instead of the
    target: install run from the folder that holds the interpreter would pass a target without
    one, and the hooks would fail to start."""
    elsewhere = tmp_path / "elsewhere"
    _add_interpreter(elsewhere)
    target = _make_repo(tmp_path)
    monkeypatch.chdir(elsewhere)

    assert _install(target) == 3
    assert not (target / T.MARKER).exists()


def test_a_target_folder_with_a_non_ascii_name_installs(tmp_path, capsys):
    """Breaks if git's output is decoded with the locale code page: git prints the work tree's
    top folder as UTF-8, so a folder named in letters the code page cannot hold would not equal
    itself and a correct target would be refused as 'inside the work tree'. The name is Japanese,
    which the Windows western code page cannot encode."""
    target = _make_repo(tmp_path, name="日本語")
    _add_interpreter(target)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    assert (target / T.MARKER).exists()


def test_install_twice_refuses_and_changes_nothing(tmp_path, capsys):
    """Breaks if a second install runs: it could overwrite what the owner edited since the first."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    capsys.readouterr()
    before = _snapshot(target)

    assert _install(target) == 1
    assert "already installed" in capsys.readouterr().err
    assert _snapshot(target) == before


def test_install_refuses_an_extra_argument(tmp_path):
    """Breaks if two targets are accepted and one is silently used: install would write to a
    folder the owner did not mean."""
    target = _make_repo(tmp_path)
    other = _make_repo(tmp_path, name="other")
    before = _snapshot(target), _snapshot(other)

    with pytest.raises(SystemExit) as error:
        T.main(["install", str(target), str(other)], root=REPO)

    assert error.value.code != 0
    assert (_snapshot(target), _snapshot(other)) == before


def test_no_allow_list_is_created():
    """Breaks if the merge creates or fills `permissions.allow`: a project that granted nothing
    would be handed the template's list, and allow is the owner's alone."""
    merged, conflicts = T.merge_settings({"env": {}}, _template_settings())

    assert conflicts == []
    assert merged["permissions"]["deny"]
    assert "allow" not in merged["permissions"]


# ---- refusals ---------------------------------------------------------------


def _committed(files):
    def build(tmp_path, monkeypatch):
        return REPO, _make_repo(tmp_path, files)
    return build


def _plain_folder(tmp_path, monkeypatch):
    target = tmp_path / "plain"
    target.mkdir()
    return REPO, target


def _git_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "GIT", "no-such-git-program-xyz")
    return REPO, _make_repo(tmp_path, {"a.txt": "a"})


def _subfolder(tmp_path, monkeypatch):
    repo = _make_repo(tmp_path, {"sub/x.txt": "x"})
    return REPO, repo / "sub"


def _corrupt_index(tmp_path, monkeypatch):
    repo = _make_repo(tmp_path, {"a.txt": "a"})
    (repo / ".git" / "index").write_bytes(b"garbage")
    return REPO, repo


def _untracked(tmp_path, monkeypatch):
    repo = _make_repo(tmp_path, {"a.txt": "a"})
    # A tracked file whose modification time moved but whose bytes did not makes git's index
    # stale, which an ordinary `git status` refreshes by rewriting `.git/index`: the snapshot
    # must catch that. Set explicitly, because a rewrite right after the commit can fall within
    # the index's own timestamp and leave nothing to refresh.
    stamp = (repo / "a.txt").stat().st_mtime_ns - 5_000_000_000
    os.utime(repo / "a.txt", ns=(stamp, stamp))
    _put(repo, "new.txt", "new")
    return REPO, repo


def _modified(tmp_path, monkeypatch):
    repo = _make_repo(tmp_path, {"a.txt": "a"})
    _put(repo, "a.txt", "changed")
    return REPO, repo


def _hidden_untracked(tmp_path, monkeypatch):
    repo = _make_repo(tmp_path, {"a.txt": "a"})
    _git(repo, "config", "status.showUntrackedFiles", "no")
    _put(repo, "new/deep/file.txt", "new")
    return REPO, repo


def _stale_template(tmp_path, monkeypatch):
    template = _template_copy(tmp_path)
    (template / LOOP).write_bytes((template / LOOP).read_bytes() + b"edited\n")
    return template, _make_repo(tmp_path, {"a.txt": "a"})


def _unruled_settings_key(tmp_path, monkeypatch):
    template = _template_copy(tmp_path)
    settings = _template_settings()
    settings["statusLine"] = {}
    (template / T.SETTINGS).write_bytes(json.dumps(settings, indent=2).encode("utf-8"))
    return template, _make_repo(tmp_path, {"a.txt": "a"})


def _unruled_permissions_key(tmp_path, monkeypatch):
    template = _template_copy(tmp_path)
    settings = _template_settings()
    settings["permissions"]["ask"] = []
    (template / T.SETTINGS).write_bytes(json.dumps(settings, indent=2).encode("utf-8"))
    return template, _make_repo(tmp_path, {"a.txt": "a"})


REFUSALS = [
    ("template checkout", _committed({T.TEMPLATE_SCRIPT: "x"}), ["is a template checkout"]),
    (
        "template checkout holding a marker",
        _committed({T.TEMPLATE_SCRIPT: "x", T.MARKER: "0.1.0\n"}),
        ["is a template checkout"],
    ),
    ("marker only", _committed({T.MARKER: "0.1.0\n"}), ["already installed"]),
    (
        "marker and record",
        _committed({T.MARKER: "0.1.0\n", T.RECORD: "{}\n"}),
        ["already installed"],
    ),
    ("record only", _committed({T.RECORD: "{}\n"}), ["repair it with update"]),
    ("git missing", _git_missing, ["git could not be run"]),
    ("plain folder", _plain_folder, ["is not a git work tree"]),
    ("subfolder", _subfolder, ["is inside the work tree at"]),
    ("corrupt index", _corrupt_index, ["git status failed"]),
    ("untracked file", _untracked, ["has uncommitted changes"]),
    ("modified file", _modified, ["has uncommitted changes"]),
    ("hidden untracked", _hidden_untracked, ["has uncommitted changes"]),
    ("stale template", _stale_template, ["does not match its files"]),
    ("template key with no rule", _unruled_settings_key, ["has no merge rule"]),
    (
        "template permissions key with no rule",
        _unruled_permissions_key,
        ["has no merge rule", "permissions.ask"],
    ),
    (
        "agent not a string",
        _committed({T.SETTINGS: json.dumps({"agent": 5})}),
        ["agent must be a string"],
    ),
    (
        "hooks not an object",
        _committed({T.SETTINGS: json.dumps({"hooks": ["x"]})}),
        ["hooks must be an object"],
    ),
    (
        "hooks event not a list",
        _committed({T.SETTINGS: json.dumps({"hooks": {"SessionStart": "x"}})}),
        ["hooks.SessionStart must be a list"],
    ),
    (
        "deny not a list",
        _committed({T.SETTINGS: json.dumps({"permissions": {"deny": "x"}})}),
        ["permissions.deny must be a list"],
    ),
    (
        "project settings missing a key",
        _committed({T.PROJECT: json.dumps({"code_dirs": ["src"]})}),
        ["project settings:"],
    ),
    ("settings not an object", _committed({T.SETTINGS: "["}), ["is not a JSON object"]),
    (
        "env a list",
        _committed({T.SETTINGS: json.dumps({"env": ["x"]})}),
        ["env must be an object"],
    ),
    (
        "different agent",
        _committed({T.SETTINGS: json.dumps({"agent": "other"})}),
        ["settings conflict: agent"],
    ),
    (
        "agent and env",
        _committed(
            {T.SETTINGS: json.dumps({"agent": "other", "env": {"DISABLE_TELEMETRY": "0"}})}
        ),
        ["settings conflict: agent", "settings conflict: env.DISABLE_TELEMETRY"],
    ),
    (
        "two collisions",
        _committed({LOOP: "mine\n", CODER: "mine\n"}),
        ["already exists with different content", LOOP, CODER],
    ),
]


@pytest.mark.parametrize(
    ("build", "stems"), [(b, s) for _, b, s in REFUSALS], ids=[i for i, _, _ in REFUSALS]
)
def test_each_refusal_changes_nothing(tmp_path, monkeypatch, capsys, build, stems):
    """Breaks if any refusal lets install write, or writes a byte before refusing: the promise is
    that a refused install leaves the target, `.git` included, exactly as it was, and says why."""
    root, target = build(tmp_path, monkeypatch)
    before = _snapshot(target)

    rc = T.main(["install", str(target)], root=root)

    err = capsys.readouterr().err
    assert rc == 1, err
    for stem in stems:
        assert stem in err, (stem, err)
    assert _snapshot(target) == before


# ---- failures after copying ---------------------------------------------------


def _other_bytes(rel, data):
    return b"other\n" if rel == LOOP else data


def _skipped(rel, data):
    return None if rel == LOOP else data


def _broken_settings(rel, data):
    return b"{" if rel == T.SETTINGS else data


def _broken_project(rel, data):
    return b"{}" if rel == T.PROJECT else data


def _settings_as(text):
    def inject(rel, data):
        return text.encode("utf-8") if rel == T.SETTINGS else data
    return inject


_LACKING = _settings_as("{}")
_CONFLICTING = _settings_as(json.dumps({**_template_settings(), "agent": "other"}))
_MISSHAPEN = _settings_as(json.dumps({**_template_settings(), "agent": 5}))


@pytest.mark.parametrize(
    ("injected", "failing", "interpreter_present", "stem"),
    [
        (_other_bytes, "_check_files", True, ""),
        (_skipped, "_check_files", True, ""),
        (_broken_settings, "_check_settings", True, ""),
        (_LACKING, "_check_settings", True, "lacks entries the template requires"),
        (_CONFLICTING, "_check_settings", True, "conflicts with the template at agent"),
        (_MISSHAPEN, "_check_settings", True, "agent must be a string"),
        (_broken_project, "_check_project", True, ""),
        (None, "_check_interpreter", False, ""),
    ],
    ids=["file with other bytes", "file skipped", "settings broken",
         "settings lacking the template's entries", "settings in conflict",
         "settings of the wrong shape", "project broken", "no interpreter"],
)
def test_a_failed_check_leaves_no_marker(
    tmp_path, monkeypatch, capsys, injected, failing, interpreter_present, stem
):
    """Breaks if a failed install is marked as done, if a check can be skipped without a case
    noticing (each case fails exactly one check and the other three must return no problem), or
    if the install record is not kept, which is what stops a second install from running."""
    target = _make_repo(tmp_path)
    if interpreter_present:
        _add_interpreter(target)
    real_write = T._write_file

    if injected is not None:
        def wrapped_write(tgt, rel, data):
            out = injected(rel, data)
            if out is not None:
                real_write(tgt, rel, out)
        monkeypatch.setattr(T, "_write_file", wrapped_write)

    results = {}
    for name in CHECKS:
        def recorded(*args, _name=name, _real=getattr(T, name)):
            results[_name] = _real(*args)
            return results[_name]
        monkeypatch.setattr(T, name, recorded)

    rc = _install(target)

    err = capsys.readouterr().err
    assert rc == 3, err
    assert not (target / T.MARKER).exists()
    assert (target / T.RECORD).exists()
    assert results[failing], results
    for name in CHECKS:
        if name != failing:
            assert results[name] == [], (name, results[name])
    assert results[failing][0] in err
    assert stem in results[failing][0]

    assert _install(target) == 1
    assert "holds an install record but no marker" in capsys.readouterr().err


# ---- the classification and walk rules the manifest tests left open --------------------


@pytest.mark.parametrize(
    ("rel", "expected"),
    [
        (".ai-context/tools/templates/x.py", "managed"),
        (".ai-context/tools/template.py", "managed"),
        (".ai-context/tools/template/sub/x.py", "not shipped"),
        ("tests/test_template_data/x.json", "not shipped"),
        ("tests/sub/test_template_x.py", "managed"),
    ],
)
def test_look_alike_and_nested_paths_are_classed(rel, expected):
    """Breaks if a folder that only starts like the template's (`templates/`), a file with the
    folder's name, or a nested path is classed by prefix or by depth: install would copy a file
    that belongs to the template repository, or leave out one that belongs in a project."""
    assert T.classify(rel) == expected


def test_classify_refuses_a_path_in_two_classes(monkeypatch):
    """Breaks if a path in two classes is quietly given one: install and update would treat the
    same file two ways."""
    monkeypatch.setattr(T, "SEEDS", T.SEEDS + ("README.md",))

    with pytest.raises(ValueError, match="seed, not shipped"):
        T.classify("README.md")


def test_the_walk_sorts_by_code_point(tmp_path):
    """Breaks if the walk keeps the filesystem's order: the manifest would list the same tree in
    a different order on another machine, and the same version would give two records."""
    _put(tmp_path, ".gitignore", "tasks/\n")
    _put(tmp_path, "a.md", "a")
    _put(tmp_path, "B.md", "b")

    assert T.walk(tmp_path) == [".gitignore", "B.md", "a.md"]


def test_the_manifest_file_layout(tmp_path):
    """Breaks if the manifest's indentation or key order changes: the record would differ byte
    for byte from the committed one and the stale-manifest test would fail on every machine."""
    _put(tmp_path, ".gitignore", "tasks/\n")
    _put(tmp_path, "a.md", b"hi\n")
    (tmp_path / ".ai-context").mkdir()

    assert T.main(["manifest"], root=tmp_path) == 0

    expected = (
        '{\n  "files": {\n    "a.md": {\n      "protected": false,\n      "sha256": "'
        + _sha(b"hi\n")
        + '"\n    }\n  },\n  "version": "'
        + T.VERSION
        + '"\n}\n'
    )
    assert (tmp_path / T.RECORD).read_bytes() == expected.encode("utf-8")


def test_the_walk_skips_a_git_file(tmp_path):
    """Breaks if a `.git` file (a worktree's pointer, not a folder) is listed: it would be
    installed as a managed file and point the project at the template's repository."""
    _put(tmp_path, ".gitignore", "tasks/\n")
    _put(tmp_path, ".git", "gitdir: elsewhere")
    _put(tmp_path, "a.md", "a")

    assert T.walk(tmp_path) == [".gitignore", "a.md"]


def test_a_lone_carriage_return_is_content(tmp_path):
    """Breaks if every carriage return is stripped before the checksum: two files that differ in
    a lone one would be one file to the manifest. Only a CRLF pair is a line ending."""
    paths = {}
    for name, data in {"cr": b"a\rb", "plain": b"ab", "crlf": b"a\r\n", "lf": b"a\n"}.items():
        paths[name] = _put(tmp_path, name, data)

    assert T.file_sha256(paths["cr"]) != T.file_sha256(paths["plain"])
    assert T.file_sha256(paths["crlf"]) == T.file_sha256(paths["lf"])


def test_the_manifest_leaves_out_template_only_tests(tmp_path):
    """Breaks if a template-only test is listed as managed: install would copy it into a project
    where it fails against the project's own tree."""
    _put(tmp_path, ".gitignore", "tasks/\n")
    _put(tmp_path, "tests/test_template_z.py", "x")
    _put(tmp_path, "tests/test_y.py", "y")

    assert list(T.build_manifest(tmp_path)["files"]) == ["tests/test_y.py"]


# ---- exit codes and the git isolation -------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [
        lambda target: [],
        lambda target: ["install"],
        lambda target: ["uninstall", str(target), "--frob"],
    ],
    ids=["no command", "no target", "unknown option"],
)
def test_a_wrong_command_line_exits_2(tmp_path, argv):
    """Breaks if a mistyped command line exits 1 or returns: the README names 2 as the code for a
    wrong command line that wrote nothing, and a reader who sees 1 is told to look for a
    half-written project."""
    target = _make_repo(tmp_path)
    before = _snapshot(target)

    with pytest.raises(SystemExit) as error:
        T.main(argv(target), root=REPO)

    assert error.value.code == 2
    assert _snapshot(target) == before


def test_a_python_error_after_a_write_is_not_caught(tmp_path, monkeypatch):
    """Breaks if `main` catches a Python error and returns a code: the README says an error such
    as a file another program holds open exits 1 with a traceback and may come after some writes,
    and a caught one would hide the traceback that tells the reader to run `git status`."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    real_write = T._write_file
    written = []

    def write_once_then_fail(tgt, rel, data):
        if written:
            raise OSError("held open by another program")
        real_write(tgt, rel, data)
        written.append(rel)

    monkeypatch.setattr(T, "_write_file", write_once_then_fail)

    with pytest.raises(OSError):
        _install(target)

    assert len(written) == 1
    assert (target / written[0]).exists()


def test_every_git_variable_is_cleared(monkeypatch):
    """Breaks if the helper clears only a fixed list: git's own list of repository-local variables
    (read here from the installed git) and a numbered config name would reach a case, and a suite
    run from a git hook or a harness that sets one would be decided by the host."""
    listed = subprocess.run(
        ["git", "rev-parse", "--local-env-vars"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.split()
    assert listed
    for name in [*listed, "GIT_CONFIG_KEY_0", "GIT_PLANTED_BY_THIS_TEST"]:
        monkeypatch.setenv(name, "planted")

    _clear_git_environment(monkeypatch)

    assert [name for name in os.environ if name.startswith("GIT_")] == []


def test_only_the_fixtures_git_settings_reach_a_case():
    """Breaks if the fixture sets its variables before it clears, or does not call the helper: the
    case would then carry the host's `GIT_` names (an editor, a config count) or none of its own.
    The per-user folder must hold no `git` entry, or git would read its ignore file."""
    assert sorted(name for name in os.environ if name.startswith("GIT_")) == [
        "GIT_CEILING_DIRECTORIES",
        "GIT_CONFIG_GLOBAL",
        "GIT_CONFIG_NOSYSTEM",
    ]
    folder = Path(os.environ["XDG_CONFIG_HOME"])
    assert folder.is_dir()
    assert not (folder / "git").exists()


def test_the_users_global_ignore_file_is_not_read(tmp_path, tmp_path_factory, monkeypatch, capsys):
    """Breaks if the fixture leaves git's per-user folder to the host: a global ignore file naming
    a path a case plants would hide it from the clean-tree check, and an install that should
    refuse would write into a project with an untracked file."""
    home = tmp_path_factory.mktemp("home")
    _put(home, ".config/git/ignore", "new.txt\n")
    monkeypatch.setenv("HOME", str(home))
    repo = _make_repo(tmp_path, {"a.txt": "a"})
    _add_interpreter(repo)
    _put(repo, "new.txt", "new")

    rc = _install(repo)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "new.txt" in err


# ---- rows granted by install ------------------------------------------------


def _installed_approved_tools(target):
    """The installed copy of the approved-tools test, loaded from the target and not put in
    `sys.modules`, as the naming test above loads it."""
    spec = importlib.util.spec_from_file_location(
        "installed_test_approved_tools_grant", target / "tests" / "test_approved_tools.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _granted_rules(interpreter):
    return [
        rule.replace(PY, interpreter) for rule in _template_settings()["permissions"]["allow"]
    ]


@pytest.mark.parametrize(
    "case", ["fresh repository", "own settings and interpreter", "interpreter of several words"]
)
def test_install_grants_the_shipped_rows_with_the_projects_interpreter(tmp_path, capsys, case):
    """Breaks if install writes the list seed without the rows' allow rules, writes the rows or the
    rules with the template's interpreter in a project that names another, or adds a rule the list
    does not hold: the installed approved-tools test, the first thing the adopter's suite runs,
    is then red (C1, B1 or S). It runs here on the installed copy of that test. The third case
    holds the cost summary's rule, the one with a wildcard, to its command (C2) after the
    rewrite, with an interpreter of several words."""
    interpreter = {
        "fresh repository": PY,
        "own settings and interpreter": ".venv/bin/python",
        "interpreter of several words": ".venv/bin/python -X utf8",
    }[case]
    files = {}
    if case != "fresh repository":
        files = {
            T.PROJECT: _project_json(interpreter),
            T.SETTINGS: json.dumps({"env": {"MY_KEY": "1"}}, indent=2) + "\n",
        }
    target = _make_repo(tmp_path, files)
    _add_interpreter(target, interpreter.split()[0])

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    assert len(_granted_rules(interpreter)) == 4
    written = json.loads((target / T.SETTINGS).read_bytes())
    assert written["permissions"]["allow"] == _granted_rules(interpreter)
    assert (target / T.APPROVED).read_bytes() == (REPO / T.APPROVED).read_bytes().replace(
        PY.encode("utf-8"), interpreter.encode("utf-8")
    )
    _installed_approved_tools(target).test_real_approved_list_and_settings_are_consistent()


@pytest.mark.parametrize("settings", [None, {"env": {"MY_KEY": "1"}}], ids=["no settings", "own settings"])
def test_a_projects_own_list_gets_no_rows_and_no_rules(tmp_path, capsys, settings):
    """Breaks if install writes rows or rules into a project that has its own approved-tools list:
    the list is the project's, so a rule for a row it does not hold fails S there, and an allow
    list install creates with nothing in it would be left behind and recorded as created. A
    settings file install writes whole keeps the template's empty list."""
    files = {T.APPROVED: "own list\n"}
    if settings is not None:
        files[T.SETTINGS] = json.dumps(settings, indent=2) + "\n"
    target = _make_repo(tmp_path, files)
    _add_interpreter(target)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    assert (target / T.APPROVED).read_bytes() == b"own list\n"
    permissions = json.loads((target / T.SETTINGS).read_bytes())["permissions"]
    assert permissions.get("allow", "absent") == ([] if settings is None else "absent")
    recorded = json.loads((target / T.RECORD).read_text(encoding="utf-8"))["added"]["settings"]
    assert (recorded["allow"], recorded["allow_whole"]) == ([], settings is None)


def test_a_terminal_install_grants_the_rows_with_the_chosen_interpreter(tmp_path, capsys):
    """Breaks if the rows and their rules take an interpreter other than the one the user chose in
    install's terminal step, which is the one the hooks get: where the seed's interpreter is
    missing, every granted row would fail B1 and every rule C1."""
    target = _make_repo(tmp_path)
    _put(target, ".venv/pyvenv.cfg", "home = x\n")
    _put(target, ".venv/bin/python", b"")
    answers = iter([".venv/bin/python", "y"])

    rc = T.main(["install", str(target)], root=REPO, ask=lambda prompt: next(answers))

    assert rc == 0, capsys.readouterr().err
    written = json.loads((target / T.SETTINGS).read_bytes())
    assert written["permissions"]["allow"] == _granted_rules(".venv/bin/python")
    _installed_approved_tools(target).test_real_approved_list_and_settings_are_consistent()
