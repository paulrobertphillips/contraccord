"""Uninstall: what it takes back, what it leaves, and the record that tells the two apart.

`template.py uninstall` takes the template out of a project and nothing else. It promises that it
removes a file only while it is unchanged, a settings entry only while it holds the value install
wrote, and a folder only when it emptied it; that it names what it leaves; that without `--apply`
it writes nothing and with it does exactly what it printed; that every refusal is decided before
the first write and leaves the target, `.git` included, as it was; that the record and the marker
go last, so an interrupted run can be finished; and that it never writes to git. All of it rests
on `added`, the section of the install record that install and update fill with what they put
into the project's own files, so the first group here pins the record and update's report of a
recorded entry the template has dropped. A promise like these is only as good as the exit code,
so each refusal compares a byte-for-byte snapshot of the whole target before and after.

The milestone plan gives this slice one new test file, so it also carries the record, the
dropped-entry report and the ancestor-folder cases for install and update (the last group).

Every target is built under a temporary folder with a local `git init`; nothing reads the
network, this repository's own git state or a real project. An autouse fixture points git at an
empty config, stops it looking for a repository above the temporary folder and clears every
inherited git variable, so no case is decided by the machine's git configuration or by an
enclosing repository. A test commits only the paths it names, never with `git add -A` or
`commit -a`.

A case that needs the template installed and committed, with nothing of the project's own,
starts from a copy of one such target, built once for this file by the first case that asks for
it and so under that case's fixture. Each copy is the case's own, at `tmp_path`, `.git`
included, so a byte-for-byte snapshot of it is the same check it was on a target built in
place. The copy carries `core.trustctime=false`, without which its first `git status` would
re-read every file. Every other case builds its own target, and every case whose subject is
install runs a real install.

This file belongs to the template repository only (its name starts `test_template_`, which the
not-shipped rule covers): it works on folders it builds itself and never on a project.
"""
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / ".ai-context" / "tools" / "template" / "template.py"

_spec = importlib.util.spec_from_file_location("template_uninstall_test_subject", SCRIPT)
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

PY = ".venv/Scripts/python.exe"
OWN_PY = ".venv/bin/python"
LOOP = ".ai-context/loop.md"
PLANS = ".ai-context/plans.md"
SESSION = ".ai-context/SESSION.md"
CODER = ".claude/agents/coder.md"
SITE = "docs/contraccord.html"
STEM_CHANGED = "changed since install"
REPORT = "no longer in the template, not removed:"
NEW_DENY = "Bash(a new deny)"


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
    set. The empty config lives outside `tmp_path`, which a case may turn into a work tree of its
    own."""
    _clear_git_environment(monkeypatch)
    config = tmp_path_factory.mktemp("gitconfig") / "empty.gitconfig"
    config.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("xdg")))


class _Stop(Exception):
    """Raised by a case to stop a command partway through its writes."""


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


def _tree(target):
    """`_snapshot` without anything under `.git`."""
    return {
        rel: data
        for rel, data in _snapshot(target).items()
        if rel != ".git" and not rel.startswith(".git/")
    }


def _git_entries(target):
    return {
        rel: data
        for rel, data in _snapshot(target).items()
        if rel == ".git" or rel.startswith(".git/")
    }


def _commit_all(target):
    """Commit every change in the work tree, staging each path by name (never `add -A`, `.` or
    `-u`). `git add --` of a deleted path stages its removal."""
    status = subprocess.run(
        ["git", "-C", str(target), "status", "--porcelain", "-z", "--untracked-files=all"],
        check=True,
        capture_output=True,
    ).stdout.decode("utf-8")
    entries = status.split("\0")
    paths = []
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if not entry:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC":
            index += 1
    if not paths:
        return
    _git(target, "add", "--", *paths)
    _git(target, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "-m", "step")


def _install(target, root=REPO):
    return T.main(["install", str(target)], root=root)


def _update(target, root, *approve):
    args = ["update", str(target)]
    for path in approve:
        args += ["--approve", path]
    return T.main(args, root=root)


def _uninstall(target, apply=False):
    return T.main(["uninstall", str(target)] + (["--apply"] if apply else []))


def _lines(out):
    """Stdout's item lines: everything but the last line."""
    return out.splitlines()[:-1]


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


def _dump(obj):
    return json.dumps(obj, indent=2) + "\n"


def _template_copy(tmp_path):
    """A copy of the template's tree, so a case can edit the template without touching it."""
    dest = tmp_path / "template"
    for rel in T.walk(REPO):
        _put(dest, rel, (REPO / rel).read_bytes())
    return dest


def _new_template(tmp_path, edits):
    """A copy of the template with `edits` applied ({rel: bytes, or None to delete}) and its
    manifest rebuilt."""
    copy_ = _template_copy(tmp_path)
    for rel, data in edits.items():
        if data is None:
            (copy_ / rel).unlink()
        else:
            _put(copy_, rel, data)
    assert T.main(["manifest"], root=copy_) == 0
    return copy_


def _appended(rel, text="changed\n"):
    """The template's file `rel` with a line added at the end."""
    return (REPO / rel).read_bytes() + text.encode("utf-8")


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


def _record(target):
    return json.loads((target / T.RECORD).read_text(encoding="utf-8"))


def _installed_committed(tmp_path, files=None):
    """An installed target (rc 0) whose install is committed, so its work tree is clean, at
    `tmp_path/proj`. With no `files` it is a copy of this file's one shared build, made by the
    first call and kept for the rest of the file; `files` makes a target of its own, built in
    place."""
    if files is None:
        if "source" not in _SHARED:
            source = _build_installed_committed(Path(tempfile.mkdtemp(dir=_SHARED["base"])))
            _git(source, "config", "core.trustctime", "false")
            _SHARED["source"] = source
        target = tmp_path / "proj"
        shutil.copytree(_SHARED["source"], target)
        return target
    return _build_installed_committed(tmp_path, files)


def _build_installed_committed(tmp_path, files=None):
    """A new repository with the interpreter, a real install (rc 0) and one commit of it."""
    target = _make_repo(tmp_path, files)
    _add_interpreter(target)
    assert _install(target) == 0
    _commit_all(target)
    return target


_SHARED = {}


@pytest.fixture(scope="module", autouse=True)
def _shared_build_folder(tmp_path_factory):
    """A folder for this file's one shared build (`_installed_committed`), removed with everything
    in it after the file's last case. The build itself is made by the first case that needs it,
    so it runs under that case's git isolation; git marks its object files read-only on Windows,
    hence `_force_remove`."""
    _SHARED["base"] = tmp_path_factory.mktemp("shared-build")
    yield
    base = _SHARED["base"]
    _SHARED.clear()
    shutil.rmtree(base, onexc=_force_remove)


def _dangling_link(path):
    """A link at `path` whose folder is gone: `exists()` is False, `lexists` is True and nothing
    can be created under it. A symbolic link needs a privilege this host's user lacks, so on
    Windows it is a directory junction (CPython's own `_winapi`), which behaves the same."""
    path = Path(path)
    gone = path.with_name(path.name + "-gone")
    gone.mkdir()
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(gone), str(path))
        gone.rmdir()
    else:
        os.symlink(gone, path)
        gone.rmdir()
    assert os.path.lexists(path) and not path.exists()


def _exclude(target, pattern):
    with open(target / ".git" / "info" / "exclude", "a", encoding="utf-8") as handle:
        handle.write(pattern + "\n")


def _force_remove(function, path, error):
    os.chmod(path, stat.S_IWRITE)
    function(path)


def _empty_shape():
    return {
        "seeds": {},
        "settings": {
            "whole": False, "agent": None, "env": {}, "deny": [], "allow": [],
            "allow_whole": False, "hooks": {},
        },
        "gitignore": {"whole": False, "lines": []},
        "held": [],
    }


EXISTING_SETTINGS = {
    "env": {"MY_KEY": "1"},
    "hooks": {
        "SessionStart": [
            {"matcher": "startup", "hooks": [{"type": "command", "command": "echo hi"}]}
        ]
    },
    "permissions": {"allow": ["Bash(ls)"], "deny": ["SendMessage"]},
}

# The project in the install tests' "existing project" case: its own files, which uninstall must
# give back byte for byte.
OWN = {
    "CLAUDE.md": "own claude\n",
    "tests/test_own.py": "def test_own():\n    pass\n",
    "pytest.ini": "[pytest]\n",
    T.PROJECT: _project_json(OWN_PY),
    T.GITIGNORE: "# own comment\n.venv/\n",
    T.SETTINGS: _dump(EXISTING_SETTINGS),
}

# Read from the template's own ignore file, so a line added there needs no change here.
TEMPLATE_PATTERNS = [
    line.strip()
    for line in (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.strip().startswith("#")
]


# ---- the record and update's report ---------------------------------------------


def test_install_records_what_it_added_to_an_empty_repository(tmp_path, capsys):
    """Breaks if install loses track of anything it put in, which uninstall would then leave
    behind, or writes a record in a layout a no-op update would rewrite."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    record = _record(target)
    template = _template_settings()
    assert record["added"] == {
        "seeds": {rel: _sha((REPO / _seed_source(rel)).read_bytes()) for rel in T.SEEDS},
        "settings": {
            "whole": True,
            "agent": "architecture-strategist",
            "env": template["env"],
            "deny": template["permissions"]["deny"],
            "allow": template["permissions"]["allow"],
            "allow_whole": True,
            "hooks": template["hooks"],
        },
        "gitignore": {"whole": True, "lines": TEMPLATE_PATTERNS},
        "held": [],
    }
    assert len(record["added"]["settings"]["env"]) == 4
    assert len(record["added"]["settings"]["deny"]) == 7
    assert len(record["added"]["settings"]["allow"]) == 4
    assert len(record["added"]["gitignore"]["lines"]) == len(TEMPLATE_PATTERNS) >= 1
    without = {key: value for key, value in record.items() if key != "added"}
    assert without == json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    assert (target / T.RECORD).read_bytes() == (
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")


@pytest.mark.parametrize("case", ["existing project", "own agent"])
def test_install_records_only_what_it_added(tmp_path, capsys, case):
    """Breaks if the record claims something the project already had, which uninstall would then
    delete from the project's own files."""
    if case == "own agent":
        target = _make_repo(
            tmp_path, {T.SETTINGS: _dump({"agent": "architecture-strategist"})}
        )
        _add_interpreter(target)
    else:
        target = _make_repo(tmp_path, OWN)
        _add_interpreter(target, OWN_PY)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    added = _record(target)["added"]
    if case == "own agent":
        assert added["settings"]["agent"] is None
        assert added["settings"]["whole"] is False
        return
    template = _template_settings()
    session_group = copy.deepcopy(template["hooks"]["SessionStart"][0])
    guard_group = copy.deepcopy(template["hooks"]["PreToolUse"][0])
    for group in (session_group, guard_group):
        for hook in group["hooks"]:
            hook["command"] = hook["command"].replace(PY, OWN_PY)
    seeds = {
        rel: _sha((REPO / _seed_source(rel)).read_bytes())
        for rel in T.SEEDS
        if rel not in ("CLAUDE.md", "pytest.ini", T.PROJECT)
    }
    # The list seed is written with the project's interpreter, so its checksum is of those bytes.
    seeds[T.APPROVED] = _sha(
        (REPO / T.APPROVED).read_bytes().replace(PY.encode("utf-8"), OWN_PY.encode("utf-8"))
    )
    assert added == {
        "seeds": seeds,
        "settings": {
            "whole": False,
            "agent": "architecture-strategist",
            "env": template["env"],
            "deny": template["permissions"]["deny"][1:],
            "allow": [rule.replace(PY, OWN_PY) for rule in template["permissions"]["allow"]],
            "allow_whole": False,
            "hooks": {"SessionStart": [session_group], "PreToolUse": [guard_group]},
        },
        "gitignore": {"whole": False, "lines": [p for p in TEMPLATE_PATTERNS if p != ".venv/"]},
        "held": [],
    }
    assert len(added["seeds"]) == 6
    assert "MY_KEY" not in added["settings"]["env"]
    assert "SendMessage" not in added["settings"]["deny"]


def _loop_as_held(flip):
    """The template's `loop.md` as a project might already hold it: the same bytes, or the same
    text with the other line ending (the same checksum, a different file)."""
    template = (REPO / LOOP).read_bytes()
    if flip == "same bytes":
        return template
    data = (
        template.replace(b"\r\n", b"\n")
        if b"\r\n" in template
        else template.replace(b"\n", b"\r\n")
    )
    assert data != template
    return data


@pytest.mark.parametrize("flip", ["same bytes", "other line endings"])
def test_install_records_each_managed_path_it_found_identical(tmp_path, capsys, flip):
    """Breaks if install does not write down a managed file it found already in place with the
    template's checksum, or writes down one it wrote itself: uninstall would then delete the
    project's own file, or leave the template's behind."""
    target = _make_repo(tmp_path, {LOOP: _loop_as_held(flip)})
    _add_interpreter(target)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    assert _record(target)["added"]["held"] == [LOOP]


def _settings_with(mutate):
    obj = _template_settings()
    mutate(obj)
    return _dump(obj).encode("utf-8")


def test_update_adds_to_the_record_and_never_removes(tmp_path, capsys):
    """Breaks if update forgets what install added, or does not record its own additions, or
    clears a `whole` flag: uninstall would then leave an entry behind or keep a file it wrote."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    first = _record(target)["added"]
    assert first["settings"]["whole"] and first["gitignore"]["whole"]

    def change(obj):
        obj["permissions"]["deny"].append(NEW_DENY)
        obj["env"]["NEW_KEY"] = "1"
        del obj["env"]["DISABLE_TELEMETRY"]

    template = _new_template(
        tmp_path,
        {T.SETTINGS: _settings_with(change), T.GITIGNORE: _appended(T.GITIGNORE, "new-pattern/\n")},
    )
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    expected = copy.deepcopy(first)
    expected["settings"]["deny"].append(NEW_DENY)
    expected["settings"]["env"]["NEW_KEY"] = "1"
    expected["gitignore"]["lines"].append("new-pattern/")
    assert _record(target)["added"] == expected
    assert "DISABLE_TELEMETRY" in _record(target)["added"]["settings"]["env"]


@pytest.mark.parametrize("deleted", ["settings", "ignore file"])
def test_update_records_a_file_it_writes_whole(tmp_path, capsys, deleted):
    """Breaks if uninstall would later leave a hollow file update wrote, or delete one update did
    not write, which holds the project's own entries."""
    target = _make_repo(
        tmp_path,
        {T.SETTINGS: _dump({"env": {"MY_KEY": "1"}}), T.GITIGNORE: "own/\n"},
    )
    _add_interpreter(target)
    assert _install(target) == 0
    before = _record(target)["added"]
    assert before["settings"]["whole"] is False and before["gitignore"]["whole"] is False
    (target / (T.SETTINGS if deleted == "settings" else T.GITIGNORE)).unlink()
    capsys.readouterr()

    rc = _update(target, REPO)

    assert rc == 0, capsys.readouterr().err
    added = _record(target)["added"]
    assert added["settings"]["whole"] is (deleted == "settings")
    assert added["gitignore"]["whole"] is (deleted == "ignore file")


def _drop_agent(obj):
    del obj["agent"]


def _drop_env(obj):
    del obj["env"]["DISABLE_TELEMETRY"]


def _drop_deny(obj):
    obj["permissions"]["deny"].remove("Bash(git push)")


def _drop_hook(obj):
    del obj["hooks"]["PreToolUse"]


@pytest.mark.parametrize(
    ("drop", "name"),
    [
        (_drop_agent, "agent"),
        (_drop_env, "env.DISABLE_TELEMETRY"),
        (_drop_deny, "permissions.deny Bash(git push)"),
        (_drop_hook, "hooks.PreToolUse Edit|Write|NotebookEdit"),
    ],
    ids=["agent", "env key", "deny entry", "hook"],
)
def test_update_reports_a_recorded_entry_the_template_dropped(tmp_path, capsys, drop, name):
    """Breaks if a dropped entry goes unmentioned, is removed from the project's settings or from
    the record, or if an entry the template still carries is reported (the target names another
    interpreter, so a comparison against the template's own text would report every hook)."""
    target = _make_repo(tmp_path, {T.PROJECT: _project_json(OWN_PY)})
    _add_interpreter(target, OWN_PY)
    assert _install(target) == 0
    template = _new_template(tmp_path, {T.SETTINGS: _settings_with(drop)})
    capsys.readouterr()

    rc = _update(target, template)

    out = capsys.readouterr()
    assert rc == 0, out.err
    reported = [line for line in out.out.splitlines() if line.startswith(REPORT)]
    assert reported == [f"{REPORT} {T.SETTINGS} {name}"]
    settings = json.loads((target / T.SETTINGS).read_text(encoding="utf-8"))
    recorded = _record(target)["added"]["settings"]
    if name == "agent":
        assert "agent" in settings and recorded["agent"] == "architecture-strategist"
    elif name.startswith("env."):
        assert "DISABLE_TELEMETRY" in settings["env"]
        assert "DISABLE_TELEMETRY" in recorded["env"]
    elif name.startswith("permissions"):
        assert "Bash(git push)" in settings["permissions"]["deny"]
        assert "Bash(git push)" in recorded["deny"]
    else:
        assert "PreToolUse" in settings["hooks"]
        assert "PreToolUse" in recorded["hooks"]


def test_update_does_not_report_an_agent_install_did_not_add(tmp_path, capsys):
    """Breaks if update reports the dropped `agent` of a project that already had its own: the
    report needs both that install recorded the agent and that the template dropped it, and a
    report of something install never added sends the owner after an entry that is theirs."""
    target = _make_repo(tmp_path, {T.SETTINGS: _dump({"agent": "architecture-strategist"})})
    _add_interpreter(target)
    assert _install(target) == 0
    assert _record(target)["added"]["settings"]["agent"] is None
    template = _new_template(tmp_path, {T.SETTINGS: _settings_with(_drop_agent)})
    capsys.readouterr()

    rc = _update(target, template)

    out = capsys.readouterr()
    assert rc == 0, out.err
    assert [line for line in out.out.splitlines() if line.startswith(REPORT)] == []


def _delete_deny_entry(target):
    _settings_edit(target, lambda obj: obj["permissions"]["deny"].remove("SendMessage"))


def _delete_ignore_line(target):
    path = target / T.GITIGNORE
    lines = path.read_text(encoding="utf-8").splitlines()
    lines.remove("tasks/")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _delete_hook_group(target):
    _settings_edit(target, lambda obj: obj["hooks"].pop("PreToolUse"))


@pytest.mark.parametrize(
    "delete",
    [_delete_deny_entry, _delete_ignore_line, _delete_hook_group],
    ids=["deny entry", "ignore line", "hook group"],
)
def test_update_records_a_re_added_entry_once(tmp_path, capsys, delete):
    """Breaks if update records an entry it put back a second time: uninstall would then remove a
    second copy, which the project owns. Install recorded it once, the project deleted it, update
    wrote it again, and the record must still hold one."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    delete(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    assert rc == 0, capsys.readouterr().err
    added = _record(target)["added"]
    assert added["settings"]["deny"].count("SendMessage") == 1
    assert added["gitignore"]["lines"].count("tasks/") == 1
    assert len(added["settings"]["hooks"]["PreToolUse"]) == 1


def test_update_reads_a_record_without_an_added_section_as_empty(tmp_path, capsys):
    """Breaks if a record written before `added` existed can no longer be updated, which would
    strand an install that has nothing wrong with it."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    record = _record(target)
    del record["added"]
    (target / T.RECORD).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", "utf-8")
    capsys.readouterr()

    rc = _update(target, REPO)

    assert rc == 0, capsys.readouterr().err
    assert _record(target)["added"] == _empty_shape()


def test_update_refuses_a_damaged_added_section(tmp_path, capsys):
    """Breaks if update merges into a record it cannot read and writes a damaged one back, which
    uninstall would then misread."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    record = _record(target)
    record["added"] = []
    (target / T.RECORD).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", "utf-8")
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "install record cannot be read" in err
    assert _snapshot(target) == before


# ---- round trips -----------------------------------------------------------------


@pytest.mark.parametrize(
    "case",
    [
        "empty repository",
        "existing project",
        "only an empty allow list",
        "only an env key",
        "a held managed file",
    ],
)
def test_install_then_uninstall_restores_the_target(tmp_path, capsys, case):
    """Breaks if uninstall leaves anything install added, removes anything the project had, or
    runs a git write. The two 'only' cases make the pruning steps and the hollow rule visible: a
    settings file holding only an empty allow list must survive, and one holding only an env key
    must lose the containers install created around it."""
    interpreter = PY
    if case == "empty repository":
        target = _make_repo(tmp_path)
    elif case == "existing project":
        target = _make_repo(tmp_path, OWN)
        interpreter = OWN_PY
    elif case == "only an empty allow list":
        target = _make_repo(tmp_path, {T.SETTINGS: _dump({"permissions": {"allow": []}})})
    elif case == "a held managed file":
        target = _make_repo(tmp_path, {LOOP: _loop_as_held("other line endings")})
    else:
        target = _make_repo(tmp_path, {T.SETTINGS: _dump({"env": {"MY_KEY": "1"}})})
    _add_interpreter(target, interpreter)
    before = _tree(target)
    assert _install(target) == 0
    _commit_all(target)
    git_before = _git_entries(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    assert rc == 0, capsys.readouterr().err
    assert _tree(target) == before
    assert _git_entries(target) == git_before


def test_install_update_uninstall_restores_the_target(tmp_path, capsys):
    """Breaks if what an update added (a file, a deny entry, an env key, an ignore line) is left
    behind by the uninstall that follows, because only install's additions were recorded."""
    target = _make_repo(tmp_path, OWN)
    _add_interpreter(target, OWN_PY)
    before = _tree(target)
    assert _install(target) == 0
    _commit_all(target)

    def change(obj):
        obj["permissions"]["deny"].append(NEW_DENY)
        obj["env"]["NEW_KEY"] = "1"

    template = _new_template(
        tmp_path,
        {
            LOOP: _appended(LOOP),
            "docs/new.md": "new\n",
            T.SETTINGS: _settings_with(change),
            T.GITIGNORE: _appended(T.GITIGNORE, "new-pattern/\n"),
        },
    )
    assert _update(target, template) == 0
    _commit_all(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    assert rc == 0, capsys.readouterr().err
    assert _tree(target) == before


# ---- left and listed -------------------------------------------------------------


def _edit_managed_file(target):
    (target / LOOP).write_bytes(b"mine\n")


def _edit_seed(target):
    (target / SESSION).write_bytes((target / SESSION).read_bytes() + b"mine\n")


def _settings_edit(target, change):
    path = target / T.SETTINGS
    obj = json.loads(path.read_text(encoding="utf-8"))
    change(obj)
    path.write_text(_dump(obj), encoding="utf-8", newline="\n")


def _edit_env_value(target):
    _settings_edit(target, lambda obj: obj["env"].update({"DISABLE_TELEMETRY": "0"}))


def _edit_agent(target):
    _settings_edit(target, lambda obj: obj.update({"agent": "other"}))


def _edit_hook_group(target):
    hook = {"type": "command", "command": "echo mine"}
    _settings_edit(target, lambda obj: obj["hooks"]["PreToolUse"][0]["hooks"].append(hook))


def _folder_at_managed_path(target):
    (target / LOOP).unlink()
    _put(target, LOOP + "/inner.txt", "mine\n")


def _link_at_managed_path(target):
    _exclude(target, "/" + SITE)
    (target / SITE).unlink()
    _dangling_link(target / SITE)
    # The deleted tracked file is unstaged by name and committed here: the link is excluded, so
    # `_commit_all`'s `git add` would refuse the path.
    _git(target, "rm", "--cached", "-q", "--", SITE)
    _git(target, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "-m", "link")


def _delete_own_agent(target):
    _settings_edit(target, lambda obj: obj.pop("agent"))


@pytest.mark.parametrize(
    ("edit", "leave", "gone"),
    [
        (_edit_managed_file, f"leave {LOOP}: {STEM_CHANGED}", PLANS),
        (_edit_seed, f"leave {SESSION}: {STEM_CHANGED}", LOOP),
        (
            _edit_env_value,
            f"leave {T.SETTINGS} env.DISABLE_TELEMETRY: {STEM_CHANGED}",
            LOOP,
        ),
        (_edit_agent, f"leave {T.SETTINGS} agent: {STEM_CHANGED}", LOOP),
        (
            _edit_hook_group,
            f"leave {T.SETTINGS} hooks.PreToolUse Edit|Write|NotebookEdit: {STEM_CHANGED}",
            LOOP,
        ),
        (_folder_at_managed_path, f"leave {LOOP}: {STEM_CHANGED}", PLANS),
        (_link_at_managed_path, f"leave {SITE}: {STEM_CHANGED}", LOOP),
        (_delete_own_agent, None, LOOP),
    ],
    ids=[
        "managed file",
        "seed",
        "env value",
        "agent",
        "hook group",
        "folder at a managed path",
        "dangling link at a managed path",
        "own agent deleted",
    ],
)
def test_an_edit_is_left_and_listed(tmp_path, capsys, edit, leave, gone):
    """Breaks if uninstall deletes something the project changed, or leaves it without a word, or
    stops (rather than skipping it) when an item is not what install wrote: a folder or a broken
    link where a file was, an agent the project deleted that install never recorded."""
    if edit is _delete_own_agent:
        target = _installed_committed(
            tmp_path, {T.SETTINGS: _dump({"agent": "architecture-strategist"})}
        )
    else:
        target = _installed_committed(tmp_path)
    edit(target)
    _commit_all(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    out = capsys.readouterr()
    assert rc == 0, out.err
    lines = out.out.splitlines()
    if leave is not None:
        assert leave in lines
    else:
        assert not [line for line in lines if f"{T.SETTINGS} agent" in line]
    assert not (target / gone).exists()
    if edit is _edit_managed_file:
        assert (target / LOOP).read_bytes() == b"mine\n"
    elif edit is _edit_seed:
        assert (target / SESSION).read_bytes().endswith(b"mine\n")
    elif edit is _edit_env_value:
        env = json.loads((target / T.SETTINGS).read_text(encoding="utf-8"))["env"]
        assert env["DISABLE_TELEMETRY"] == "0"
        assert "DISABLE_ERROR_REPORTING" not in env
    elif edit is _edit_agent:
        assert json.loads((target / T.SETTINGS).read_text(encoding="utf-8"))["agent"] == "other"
    elif edit is _edit_hook_group:
        obj = json.loads((target / T.SETTINGS).read_text(encoding="utf-8"))
        assert len(obj["hooks"]["PreToolUse"][0]["hooks"]) == 2
    elif edit is _folder_at_managed_path:
        assert (target / LOOP / "inner.txt").read_bytes() == b"mine\n"
    elif edit is _link_at_managed_path:
        assert os.path.lexists(target / SITE)


def test_a_settings_file_written_whole_is_kept_when_the_project_added_to_it(tmp_path, capsys):
    """Breaks if uninstall deletes the project's own permissions along with a settings file it
    wrote, or removes the project's own `allow` entry with the rules install granted."""
    target = _installed_committed(tmp_path)
    _settings_edit(target, lambda obj: obj["permissions"]["allow"].append("Bash(ls)"))
    _commit_all(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    out = capsys.readouterr()
    assert rc == 0, out.err
    assert json.loads((target / T.SETTINGS).read_text(encoding="utf-8")) == {
        "permissions": {"allow": ["Bash(ls)"]}
    }
    assert f"leave {T.SETTINGS}: holds entries install did not write" in out.out.splitlines()


def test_an_ignore_file_written_whole_is_kept_when_the_project_added_to_it(tmp_path, capsys):
    """Breaks if uninstall deletes the project's own ignore line along with a file it wrote."""
    target = _installed_committed(tmp_path)
    with open(target / T.GITIGNORE, "ab") as handle:
        handle.write(b"own/\n")
    _commit_all(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    out = capsys.readouterr()
    assert rc == 0, out.err
    assert (target / T.GITIGNORE).read_bytes() == b"own/\n"
    assert f"leave {T.GITIGNORE}: holds lines install did not write" in out.out.splitlines()


def test_a_folder_holding_the_projects_files_is_left_and_listed(tmp_path, capsys):
    """Breaks if uninstall removes a folder it did not empty, or crashes trying: the project's
    own note in `.ai-context/` must survive and the owner must be told why the folder stays."""
    target = _installed_committed(tmp_path)
    _put(target, ".ai-context/notes.md", "mine\n")
    _commit_all(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    out = capsys.readouterr()
    assert rc == 0, out.err
    assert (target / ".ai-context" / "notes.md").read_bytes() == b"mine\n"
    assert not (target / LOOP).exists()
    assert "leave .ai-context/: not empty" in out.out.splitlines()


def test_a_removed_ignore_line_names_what_it_no_longer_ignores(tmp_path, capsys):
    """Breaks if the system's own output (`tasks/`, with the session log in it) is left with no
    word to the owner once its ignore line is gone, or if a pattern that matches nothing is
    reported."""
    target = _installed_committed(tmp_path)
    _put(target, "tasks/topic/_ai_session_id.log", "id\n")
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    out = capsys.readouterr()
    assert rc == 0, out.err
    assert (target / "tasks" / "topic" / "_ai_session_id.log").exists()
    suffix = f": its {T.GITIGNORE} line was removed"
    uncovered = {
        line[len("leave "):-len(suffix)] for line in out.out.splitlines() if line.endswith(suffix)
    }
    assert uncovered == {p for p in ("tasks/", ".venv/") if p in TEMPLATE_PATTERNS}


# ---- dry run ----------------------------------------------------------------------


def _edited_own_target(tmp_path):
    """The existing project, installed, with one managed file edited, all committed."""
    target = _make_repo(tmp_path, OWN)
    _add_interpreter(target, OWN_PY)
    assert _install(target) == 0
    (target / LOOP).write_bytes(b"mine\n")
    _commit_all(target)
    return target


def test_without_apply_nothing_is_written(tmp_path, capsys, monkeypatch):
    """Breaks if a dry run changes the project: the owner reads the list to decide, so a list that
    already acted is not a choice."""
    target = _edited_own_target(tmp_path)
    before = _snapshot(target)

    def refuse(*args):
        raise AssertionError("a write path ran without --apply")

    for name in ("_write_file", "_remove_file", "_remove_folder"):
        monkeypatch.setattr(T, name, refuse)
    capsys.readouterr()

    rc = _uninstall(target)

    out = capsys.readouterr()
    assert rc == 0, out.err
    assert _snapshot(target) == before
    lines = out.out.splitlines()
    assert lines[-1] == "nothing written; re-run with --apply to make these changes"
    assert any(line.startswith("remove ") for line in lines)
    assert any(line.startswith("leave ") for line in lines)


def test_apply_does_exactly_what_the_dry_run_printed(tmp_path, capsys):
    """Breaks if the run that writes differs from the list the owner read: an item printed as
    removed must be gone afterwards and one printed as left must still be there."""
    target = _edited_own_target(tmp_path)
    capsys.readouterr()

    assert _uninstall(target) == 0
    dry = _lines(capsys.readouterr().out)
    assert _uninstall(target, apply=True) == 0
    applied = _lines(capsys.readouterr().out)

    assert dry == applied
    checked = 0
    for line in applied:
        if line.startswith(("remove ", "leave ")):
            name = line.split(" ", 1)[1].split(": ")[0]
            if name.startswith((f"{T.SETTINGS} ", f"{T.GITIGNORE} ")):
                continue
            exists = os.path.lexists(target / name.rstrip("/"))
            assert exists == line.startswith("leave "), line
            checked += 1
    assert checked > 10


def test_the_apply_summary_counts_what_it_printed(tmp_path, capsys):
    """Breaks if the closing line misstates the run: the owner reads it as the receipt, so a count
    that is not the number of `remove` and `leave` lines above it tells them something else
    happened. The counts come from the printed lines, so adding a file to the template does not
    break the case."""
    target = _edited_own_target(tmp_path)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    out = capsys.readouterr()
    assert rc == 0, out.err
    lines = out.out.splitlines()
    removed = sum(line.startswith("remove ") for line in lines[:-1])
    left = sum(line.startswith("leave ") for line in lines[:-1])
    assert 0 < left < removed
    assert lines[-1] == f"uninstalled from {target}: {removed} removed, {left} left. Commit the result."


def test_the_dry_run_lists_managed_files_then_seeds_each_by_path(tmp_path, capsys):
    """Breaks if the list the owner reads to decide changes order: managed files first, each sorted
    by path, then seeds, each sorted by path. Nothing else holds it, because
    `test_apply_does_exactly_what_the_dry_run_printed` compares two runs that agree whatever the
    order. The premise shows a single sorted loop over both would print differently."""
    target = _installed_committed(tmp_path)
    rec = _record(target)
    capsys.readouterr()

    rc = _uninstall(target)

    out = capsys.readouterr()
    assert rc == 0, out.err
    names = set(rec["files"]) | set(rec["added"]["seeds"])
    got = [
        line
        for line in out.out.splitlines()
        if line.startswith("remove ") and line[len("remove "):] in names
    ]
    want = [f"remove {r}" for r in sorted(rec["files"])] + [
        f"remove {r}" for r in sorted(rec["added"]["seeds"])
    ]
    assert want != [f"remove {r}" for r in sorted(names)]
    assert got == want


# ---- refusals ---------------------------------------------------------------------


def _no_record(tmp_path):
    return _make_repo(tmp_path, {"a.txt": "x\n"})


def _not_a_work_tree(tmp_path):
    target = _installed_committed(tmp_path)
    shutil.rmtree(target / ".git", onexc=_force_remove)
    return target


def _modified_file(tmp_path):
    target = _installed_committed(tmp_path)
    (target / "CLAUDE.md").write_bytes(b"edited\n")
    return target


def _untracked_file(tmp_path):
    target = _installed_committed(tmp_path)
    _put(target, "new.txt", "new\n")
    return target


def _template_checkout(tmp_path):
    target = _template_copy(tmp_path)
    _git(target, "init")
    _commit_all(target)
    return target


def _record_edit(change):
    def build(tmp_path):
        target = _installed_committed(tmp_path)
        record = _record(target)
        change(record)
        _put(target, T.RECORD, json.dumps(record, indent=2, sort_keys=True) + "\n")
        _commit_all(target)
        return target

    return build


def _record_not_json(tmp_path):
    target = _installed_committed(tmp_path)
    _put(target, T.RECORD, "{")
    _commit_all(target)
    return target


def _settings_bytes(data):
    def build(tmp_path):
        target = _installed_committed(tmp_path)
        _put(target, T.SETTINGS, data)
        _commit_all(target)
        return target

    return build


def _ignore_not_utf8(tmp_path):
    target = _installed_committed(tmp_path)
    _put(target, T.GITIGNORE, b"\xff\n")
    _commit_all(target)
    return target


def _drop_added(record):
    del record["added"]


def _added_a_list(record):
    record["added"] = []


def _seeds_a_list(record):
    record["added"]["seeds"] = []


def _files_key(rel):
    def change(record):
        record["files"][rel] = {"sha256": "0" * 64}

    return change


def _seeds_key(rel):
    def change(record):
        record["added"]["seeds"][rel] = "0" * 64

    return change


def _whole_not_a_bool(record):
    record["added"]["settings"]["whole"] = "no"


def _hook_command_a_list(record):
    groups = next(iter(record["added"]["settings"]["hooks"].values()))
    groups[0]["hooks"][0]["command"] = ["not", "a", "string"]


def _agent_not_a_string(record):
    record["added"]["settings"]["agent"] = 5


def _agent_missing(record):
    del record["added"]["settings"]["agent"]


def _matcher_not_a_string(record):
    groups = next(iter(record["added"]["settings"]["hooks"].values()))
    groups[0]["matcher"] = 5


def _ignore_whole_not_a_bool(record):
    record["added"]["gitignore"]["whole"] = "no"


# The whole stem, so a refusal that names another action (the install's) fails the case.
UNCOMMITTED = (
    "has uncommitted changes or untracked files, so the uninstall could not be reverted with git"
)


@pytest.mark.parametrize(
    ("build", "stem"),
    [
        (_no_record, "has no install record"),
        (_not_a_work_tree, "is not a git work tree"),
        (_modified_file, UNCOMMITTED),
        (_untracked_file, UNCOMMITTED),
        (_template_checkout, "is a template checkout"),
        (_record_not_json, "install record cannot be read"),
        (_record_edit(_drop_added), "install record cannot be read"),
        (_record_edit(_added_a_list), "install record cannot be read"),
        (_record_edit(_seeds_a_list), "install record cannot be read"),
        (_record_edit(_files_key("../victim.txt")), "install record cannot be read"),
        (_record_edit(_files_key("/abs/victim.txt")), "install record cannot be read"),
        (_record_edit(_seeds_key("../victim.txt")), "install record cannot be read"),
        (_record_edit(_seeds_key("/abs/victim.txt")), "install record cannot be read"),
        (_record_edit(_whole_not_a_bool), "install record cannot be read"),
        (_record_edit(_hook_command_a_list), "install record cannot be read"),
        (_record_edit(_agent_not_a_string), "install record cannot be read"),
        (_record_edit(_agent_missing), "install record cannot be read"),
        (_record_edit(_matcher_not_a_string), "install record cannot be read"),
        (_record_edit(_ignore_whole_not_a_bool), "install record cannot be read"),
        (_settings_bytes("["), "is not a JSON object"),
        (_settings_bytes('{"env": []}'), "env must be an object"),
        (_ignore_not_utf8, "is not UTF-8 text"),
    ],
    ids=[
        "no record",
        "not a git work tree",
        "modified file",
        "untracked file",
        "template checkout",
        "record not JSON",
        "no added section",
        "added a list",
        "seeds a list",
        "files key with ..",
        "files key absolute",
        "seeds key with ..",
        "seeds key absolute",
        "whole not a bool",
        "hook command a list",
        "agent not a string",
        "agent missing",
        "matcher not a string",
        "ignore whole not a bool",
        "settings not an object",
        "settings misshapen",
        "ignore file not UTF-8",
    ],
)
def test_each_refusal_changes_nothing(tmp_path, capsys, build, stem):
    """Breaks if any refusal writes, or if a refusal that should come first is replaced by a crash
    or by a later refusal's text: the owner runs this by hand on a real project, and a refused
    uninstall must say why and leave every byte, `.git` included, as it was."""
    target = build(tmp_path)
    before = _snapshot(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert stem in err, err
    assert _snapshot(target) == before


def _outside(target):
    return target.parent / "victim.txt"


def _absolute(target):
    return (target.parent / "victim.txt").as_posix()


@pytest.mark.parametrize(
    ("kind", "key", "victim"),
    [
        ("files", lambda t: "../victim.txt", _outside),
        ("seeds", lambda t: "../victim.txt", _outside),
        ("files", _absolute, _outside),
        ("seeds", _absolute, _outside),
        pytest.param(
            "files",
            lambda t: f"{t.drive}victim.txt",
            lambda t: t / "victim.txt",
            marks=pytest.mark.skipif(
                os.name != "nt", reason="a drive-relative name is an ordinary name on POSIX"
            ),
        ),
    ],
    ids=["files ..", "seeds ..", "files absolute", "seeds absolute", "files drive-relative"],
)
def test_a_record_path_outside_the_project_is_never_removed(tmp_path, capsys, kind, key, victim):
    """Breaks if a record that names a file outside the project is acted on: the record is data in
    the project's own tree, so a crafted or damaged one would make `--apply` delete a file the
    template never installed. The victim exists and carries the recorded checksum, so only the path
    check can save it; a refusal on exit code alone (no victim) would not show the file survived.
    The absolute key is built from `tmp_path`, so on Windows it is a drive path, which a check for
    a leading `/` lets through, and the drive-relative key resolves inside the project."""
    target = _installed_committed(tmp_path)
    path = victim(target)
    data = b"not the template's\n"
    path.write_bytes(data)
    rel = key(target)
    record = _record(target)
    if kind == "files":
        record["files"][rel] = {"sha256": _sha(data)}
    else:
        record["added"]["seeds"][rel] = _sha(data)
    _put(target, T.RECORD, json.dumps(record, indent=2, sort_keys=True) + "\n")
    _commit_all(target)
    before = _snapshot(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "install record cannot be read" in err, err
    assert _snapshot(target) == before
    assert path.read_bytes() == data


def test_an_ignore_file_with_windows_line_endings_is_cleaned(tmp_path, capsys):
    """Breaks if an ignore line is matched without its trailing carriage return stripped: an
    editor or `core.autocrlf` on the owner's platform makes every line end in one, so uninstall
    would report success and leave every template pattern in the file."""
    target = _installed_committed(tmp_path)
    data = b"\r\n".join((target / T.GITIGNORE).read_bytes().splitlines()) + b"\r\n"
    assert b"\r\n" in data
    _put(target, T.GITIGNORE, data)
    _commit_all(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    assert rc == 0, capsys.readouterr().err
    assert not (target / T.GITIGNORE).exists()


# ---- a failed install, an interruption, the order ---------------------------------


def test_a_failed_install_is_uninstalled_like_any_other(tmp_path, capsys):
    """Breaks if an install that failed its checks (a record, no marker) cannot be backed out:
    the owner would be left with a half-installed project and no way to remove it."""
    target = _make_repo(tmp_path)
    before = _tree(target)
    assert _install(target) == 3
    assert (target / T.RECORD).exists() and not (target / T.MARKER).exists()
    _commit_all(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    assert rc == 0, capsys.readouterr().err
    assert _tree(target) == before


def test_an_interrupted_uninstall_is_completed_by_a_re_run(tmp_path, capsys, monkeypatch):
    """Breaks if the record goes before the files, if an already-removed file stops or misleads
    the re-run, or if the clean-status refusal lapses: a partial uninstall is finished only after
    the owner commits or reverts what it did, and then it must finish."""
    target = _make_repo(tmp_path, OWN)
    _add_interpreter(target, OWN_PY)
    before = _tree(target)
    assert _install(target) == 0
    _commit_all(target)
    real_remove = T._remove_file
    removed = []

    def stop_at_second(tgt, rel):
        if len(removed) == 1:
            raise _Stop
        removed.append(rel)
        real_remove(tgt, rel)

    with monkeypatch.context() as patch:
        patch.setattr(T, "_remove_file", stop_at_second)
        with pytest.raises(_Stop):
            _uninstall(target, apply=True)
    assert (target / T.RECORD).exists()
    interrupted = _snapshot(target)
    capsys.readouterr()

    assert _uninstall(target, apply=True) == 1
    err = capsys.readouterr().err
    assert "has uncommitted changes" in err, err
    assert _snapshot(target) == interrupted

    _commit_all(target)
    assert _uninstall(target, apply=True) == 0
    out = capsys.readouterr().out
    assert not [line for line in out.splitlines() if removed[0] in line]
    assert _tree(target) == before


def test_the_marker_and_the_record_are_removed_last(tmp_path, capsys, monkeypatch):
    """Breaks if the record goes before the marker or before a file, or a folder goes before the
    record: an interrupted run would have no record to finish from, or leave a marker that says
    'installed' over a project with no record."""
    target = _installed_committed(tmp_path)
    events = []
    for name, kind in (
        ("_remove_file", "file"),
        ("_write_file", "write"),
        ("_remove_folder", "folder"),
    ):
        def logged(tgt, rel, *rest, _real=getattr(T, name), _kind=kind):
            events.append((_kind, rel))
            return _real(tgt, rel, *rest)

        monkeypatch.setattr(T, name, logged)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    assert rc == 0, capsys.readouterr().err
    files = [event for event in events if event[0] == "file"]
    assert files[-2:] == [("file", T.MARKER), ("file", T.RECORD)]
    record_at = events.index(("file", T.RECORD))
    folders = [index for index, event in enumerate(events) if event[0] == "folder"]
    assert folders and all(index > record_at for index in folders)


# ---- the ancestor check -----------------------------------------------------------


@pytest.mark.parametrize(
    ("folder", "path"),
    [("docs", SITE), (".claude", CODER)],
    ids=["docs", ".claude"],
)
def test_install_refuses_a_file_at_a_managed_parent(tmp_path, capsys, folder, path):
    """Breaks if install starts writing before it finds a file where a folder belongs: its first
    `mkdir` under the file would raise after dozens of writes, leaving a half-installed project.
    The `.claude` case is two levels above the file, so a check of the immediate parent fails."""
    target = _make_repo(tmp_path, {folder: "a file\n"})
    _add_interpreter(target)
    before = _snapshot(target)
    capsys.readouterr()

    rc = _install(target)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert f"{folder} is not a folder, so {path} cannot be written" in err
    assert _snapshot(target) == before


def test_install_refuses_a_file_at_a_seed_parent(tmp_path, capsys):
    """Breaks if install checks only its managed files: here the folder holds a seed and no
    managed file, so a check over managed paths alone would let the seed's write raise."""
    template = _new_template(tmp_path, {".ai-context/ideas/rules.md": None})
    target = _make_repo(tmp_path, {".ai-context/ideas": "a file\n"})
    _add_interpreter(target)
    before = _snapshot(target)
    capsys.readouterr()

    rc = _install(target, root=template)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert ".ai-context/ideas is not a folder, so .ai-context/ideas/log.md cannot be written" in err
    assert _snapshot(target) == before


def test_update_stops_on_a_file_two_levels_above_a_managed_path(tmp_path, capsys):
    """Breaks if update checks only the immediate parent of a managed path: `.claude` being a file
    would then pass for `.claude/agents/coder.md` and the write would raise after earlier ones."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    shutil.rmtree(target / ".claude")
    _put(target, ".claude", "a file\n")
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert f"local edit: .claude is not a folder in the target, so {CODER} cannot be written" in err
    assert _snapshot(target) == before


@pytest.mark.parametrize("command", ["install", "update"])
def test_a_dangling_link_at_an_ancestor_is_not_a_folder(tmp_path, capsys, command):
    """Breaks if a link whose folder is gone counts as absent: `exists()` is False for it, so a
    check built on it lets the write through and its `mkdir` raises after earlier writes."""
    if command == "install":
        target = _make_repo(tmp_path)
        _exclude(target, "/docs")
        _dangling_link(target / "docs")
        _add_interpreter(target)
        root = REPO
        stem = f"install refused: {target}: docs is not a folder, so {SITE} cannot be written"
    else:
        target = _make_repo(tmp_path)
        _add_interpreter(target)
        assert _install(target) == 0
        _exclude(target, "/docs")
        shutil.rmtree(target / "docs")
        _dangling_link(target / "docs")
        root = _new_template(tmp_path, {LOOP: _appended(LOOP)})
        stem = f"local edit: docs is not a folder in the target, so {SITE} cannot be written"
    before = _snapshot(target)
    capsys.readouterr()

    rc = T.main([command, str(target)], root=root)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert stem in err
    assert _snapshot(target) == before


def test_install_names_every_blocked_path_in_path_order(tmp_path, capsys):
    """Breaks if install lists the paths a file blocks in the order it would have written them, not
    by path: the owner reads the list to know what to move, and an order that follows the
    template's write order shifts whenever the template gains a file."""
    target = _make_repo(tmp_path, {".ai-context": "a file\n"})
    _add_interpreter(target)
    before = _snapshot(target)
    capsys.readouterr()

    rc = _install(target)

    err = capsys.readouterr().err
    assert rc == 1, err
    stem = f"install refused: {target}: .ai-context is not a folder, so "
    named = [
        line[len(stem):].split(" cannot be written")[0]
        for line in err.splitlines()
        if line.startswith(stem)
    ]
    recorded = json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    want = sorted(
        [r for r in recorded["files"] if r.startswith(".ai-context/")]
        + [r for r in T.SEEDS if r.startswith(".ai-context/")]
        + [T.RECORD, T.MARKER]
    )
    assert named == want
    assert _snapshot(target) == before


# ---- held paths and the git isolation ---------------------------------------------


def test_a_held_path_is_left_and_listed(tmp_path, capsys):
    """Breaks if uninstall removes a managed file the project already held before install, or
    removes it silently: the README promises it takes back only what install added, and the
    owner reads the list to see what stayed."""
    held = _loop_as_held("other line endings")
    target = _installed_committed(tmp_path, {LOOP: held})
    capsys.readouterr()

    assert _uninstall(target) == 0
    lines = _lines(capsys.readouterr().out)

    assert f"leave {LOOP}: held before the template managed it" in lines
    assert f"remove {LOOP}" not in lines
    assert not any(line.startswith(f"leave {LOOP}: {STEM_CHANGED}") for line in lines)

    assert _uninstall(target, apply=True) == 0
    assert (target / LOOP).read_bytes() == held


def test_a_held_path_edited_after_install_is_listed_as_held(tmp_path, capsys):
    """Breaks if uninstall tests a held file's checksum before its held status: a file the project
    held and then edited would be listed as "changed since install", which says install wrote it,
    and a later reorder could send it to removal. The README leaves it "whatever it holds now"."""
    target = _installed_committed(tmp_path, {LOOP: _loop_as_held("other line endings")})
    edited = _appended(LOOP)
    _put(target, LOOP, edited)
    _commit_all(target)
    capsys.readouterr()

    assert _uninstall(target) == 0
    lines = _lines(capsys.readouterr().out)

    assert f"leave {LOOP}: held before the template managed it" in lines
    assert not any(line.startswith(f"leave {LOOP}: {STEM_CHANGED}") for line in lines)
    assert f"remove {LOOP}" not in lines

    assert _uninstall(target, apply=True) == 0
    assert (target / LOOP).read_bytes() == edited


def test_a_held_path_deleted_after_install_gets_no_line(tmp_path, capsys):
    """Breaks if uninstall checks held status before it checks the file exists: it would print
    `leave` for a file that is not there, and the owner would look for something already gone."""
    target = _installed_committed(tmp_path, {LOOP: _loop_as_held("same bytes")})
    (target / LOOP).unlink()
    _commit_all(target)
    capsys.readouterr()

    assert _uninstall(target) == 0
    lines = _lines(capsys.readouterr().out)

    assert not any(LOOP in line for line in lines)


@pytest.mark.parametrize(
    "damage",
    [
        lambda added: added.pop("held"),
        lambda added: added.__setitem__("held", LOOP),
        lambda added: added.__setitem__("held", [1]),
    ],
    ids=["held deleted", "held a string", "held holds a number"],
)
def test_a_damaged_held_list_is_refused(tmp_path, capsys, damage):
    """Breaks if a record with no `held`, a string, or a non-string entry is read as usable: a
    missing list read as empty would delete every file the project held, and a string would make
    `path in held` a substring test."""
    target = _record_edit(lambda record: damage(record["added"]))(tmp_path)
    before = _snapshot(target)
    capsys.readouterr()

    rc = _uninstall(target, apply=True)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "install record cannot be read" in err
    assert _snapshot(target) == before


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


# ---- rows granted by install ------------------------------------------------


def test_a_record_from_before_the_grant_is_read_as_granting_nothing(tmp_path, capsys):
    """Breaks if a record written before install granted rows, which has neither `allow` nor
    `allow_whole`, can no longer be updated or uninstalled: every project installed before the
    grant existed would be stranded. Such an install granted nothing, so both read as empty."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    record = _record(target)
    del record["added"]["settings"]["allow"]
    del record["added"]["settings"]["allow_whole"]
    (target / T.RECORD).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", "utf-8")
    capsys.readouterr()

    rc = _update(target, REPO)

    assert rc == 0, capsys.readouterr().err
    settings = _record(target)["added"]["settings"]
    assert (settings["allow"], settings["allow_whole"]) == ([], False)


@pytest.mark.parametrize(
    ("key", "value"),
    [("allow", "Bash(x)"), ("allow", [1]), ("allow_whole", "yes")],
    ids=["allow a string", "allow not strings", "allow_whole not a boolean"],
)
def test_update_refuses_a_damaged_allow_record(tmp_path, capsys, key, value):
    """Breaks if a recorded `allow` that is not a list of strings, or an `allow_whole` that is not
    true or false, is read: uninstall would then take a string's characters for entries, or prune
    a list on a value that means nothing."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    record = _record(target)
    record["added"]["settings"][key] = value
    (target / T.RECORD).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", "utf-8")
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "install record cannot be read" in err
    assert _snapshot(target) == before
