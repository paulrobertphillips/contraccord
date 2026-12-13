"""Update: what it replaces, what it stops on, and what it never writes.

`template.py update` brings a project that installed the template up to a newer copy of it. It
promises that it never overwrites a file the project edited, that a change to a protected file
(an agent definition, the edit guard, a test) waits for the owner's `--approve` for that very
path after the exact diff was printed, that it never writes a seed, `permissions.allow` or the
project's own settings file, that every refusal and every stop leaves the target, `.git` included,
exactly as it was (it decides every file before it writes any), and that the marker saying
"installed" is written last and only after the same four checks install runs. Those promises rest
on the script's exit code, so each stop here compares a byte-for-byte snapshot of the whole
target before and after.

The last group carries the install edges the install review left unpinned (a duplicate ignore
pattern, collision order, git output that is not UTF-8, the success line's seed count, the
five-line status cap, an absolute interpreter, a partly present hook group and the git isolation
below). The milestone plan gives the update slice one new test file, so they live here.

Every target is built under a temporary folder with a local `git init`; nothing reads the
network, this repository's own git state or a real project. An autouse fixture points git at an
empty config, stops it looking for a repository above the temporary folder and clears every
inherited git variable, so no case is decided by the machine's git configuration or by an
enclosing repository.

A case that needs the template installed but not committed, with nothing of the project's own,
starts from a copy of one such target, built once for this file by the first case that asks for
it and so under that case's fixture. Update reads no git state, so the copy is the same starting
point as a target built in place. Each copy is the case's own, at `tmp_path`, `.git` included,
so a byte-for-byte snapshot of it is the same check it was on a target built in place. Every
other case builds its own target, and every case whose subject is install runs a real install.

This file belongs to the template repository only (its name starts `test_template_`, which the
not-shipped rule covers): it works on folders it builds itself and never on a project.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / ".ai-context" / "tools" / "template" / "template.py"

_spec = importlib.util.spec_from_file_location("template_update_test_subject", SCRIPT)
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

PY = ".venv/Scripts/python.exe"
CHECKS = ("_check_files", "_check_settings", "_check_project", "_check_interpreter")
LOOP = ".ai-context/loop.md"
CODER = ".claude/agents/coder.md"
SITE = "docs/contraccord.html"
GUARDED_TEST = "tests/test_docs_integrity.py"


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


def _installed(tmp_path, files=None):
    """A target that installed the template from `REPO` (its interpreter present), not
    committed, at `tmp_path/proj`. With no `files` it is a copy of this file's one shared build,
    made by the first call and kept for the rest of the file; `files` makes a target of its own,
    built in place."""
    if files is None:
        if "source" not in _SHARED:
            _SHARED["source"] = _build_installed(Path(tempfile.mkdtemp(dir=_SHARED["base"])))
        target = tmp_path / "proj"
        shutil.copytree(_SHARED["source"], target)
        return target
    return _build_installed(tmp_path, files)


def _build_installed(tmp_path, files=None):
    """A new repository with the interpreter and a real install (rc 0), not committed."""
    target = _make_repo(tmp_path, files)
    _add_interpreter(target)
    assert _install(target) == 0
    return target


_SHARED = {}


@pytest.fixture(scope="module", autouse=True)
def _shared_build_folder(tmp_path_factory):
    """A folder for this file's one shared build (`_installed`), removed with everything in it
    after the file's last case. The build itself is made by the first case that needs it, so it
    runs under that case's git isolation. It is never committed, so git has written no
    read-only object file into it."""
    _SHARED["base"] = tmp_path_factory.mktemp("shared-build")
    yield
    base = _SHARED["base"]
    _SHARED.clear()
    shutil.rmtree(base)


def _new_template(tmp_path, edits):
    """A copy of the template with `edits` applied ({rel: bytes, or None to delete}) and its
    manifest rebuilt."""
    copy = _template_copy(tmp_path)
    for rel, data in edits.items():
        if data is None:
            (copy / rel).unlink()
        else:
            _put(copy, rel, data)
    assert T.main(["manifest"], root=copy) == 0
    return copy


def _update(target, root, *approve):
    args = ["update", str(target)]
    for path in approve:
        args += ["--approve", path]
    return T.main(args, root=root)


def _appended(rel, text="changed\n"):
    """The template's file `rel` with a line added at the end."""
    return (REPO / rel).read_bytes() + text.encode("utf-8")


def _one_line_changed(data):
    """`data` with one content line changed and its line ending kept, plus the line before and
    after (without its ending)."""
    lines = data.splitlines(keepends=True)
    for index, line in enumerate(lines):
        text = line.decode("utf-8").rstrip("\r\n")
        if index > 1 and len(text) > 5 and text[0] not in "-+":
            ending = line[len(text.encode("utf-8")):]
            changed = text + " CHANGED"
            lines[index] = changed.encode("utf-8") + ending
            return b"".join(lines), text, changed
    raise AssertionError("no line to change")


def _flipped(data):
    """`data` with the other line ending: the checksum treats both as one file."""
    if b"\r\n" in data:
        return data.replace(b"\r\n", b"\n")
    return data.replace(b"\n", b"\r\n")


def _write_logged(monkeypatch):
    log = []
    real_write = T._write_file

    def logged(tgt, rel, data):
        log.append(rel)
        real_write(tgt, rel, data)

    monkeypatch.setattr(T, "_write_file", logged)
    return log


def _failed_install(tmp_path, monkeypatch, kind):
    """A target whose install failed partway, in the way `kind` names."""
    target = _make_repo(tmp_path)
    if kind != "interpreter missing":
        _add_interpreter(target)
    real_write = T._write_file

    with monkeypatch.context() as patch:
        if kind == "file skipped":
            def skip_loop(tgt, rel, data):
                if rel != LOOP:
                    real_write(tgt, rel, data)
            patch.setattr(T, "_write_file", skip_loop)
            assert _install(target) == 3
        elif kind == "interpreter missing":
            assert _install(target) == 3
        else:
            def stop_at_record(tgt, rel, data):
                if rel == T.RECORD:
                    raise _Stop
                real_write(tgt, rel, data)
            patch.setattr(T, "_write_file", stop_at_record)
            with pytest.raises(_Stop):
                _install(target)
    assert not (target / T.MARKER).exists()
    return target


# ---- update: replacing, stopping, approving ------------------------------------


def test_an_unmodified_managed_file_is_replaced(tmp_path, capsys):
    """Breaks if update leaves an untouched template file at its old version, or keeps the old
    record so the next update compares against the wrong checksums."""
    target = _installed(tmp_path)
    new = _appended(LOOP)
    template = _new_template(tmp_path, {LOOP: new})
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    assert (target / LOOP).read_bytes() == new
    written = json.loads((target / T.RECORD).read_text(encoding="utf-8"))
    assert written.pop("added")
    assert written == json.loads((template / T.RECORD).read_text(encoding="utf-8"))
    assert (target / T.MARKER).exists()


@pytest.mark.parametrize("template_changes_it", [True, False], ids=["template changed", "template kept"])
def test_a_local_edit_stops_the_whole_run(tmp_path, capsys, template_changes_it):
    """Breaks if an edit by the project is overwritten, or if the run writes the files it could
    have replaced before stopping: a stop must leave the target exactly as it was."""
    target = _installed(tmp_path)
    (target / LOOP).write_bytes(b"mine\n")
    edits = {SITE: _appended(SITE)}
    if template_changes_it:
        edits[LOOP] = _appended(LOOP)
    template = _new_template(tmp_path, edits)
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, template)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "local edit" in err and LOOP in err
    assert _snapshot(target) == before


def test_a_folder_at_a_managed_path_stops(tmp_path, capsys):
    """Breaks if a folder where a template file belongs crashes update partway, or is written
    into: it is the project's own and must be named and left."""
    target = _installed(tmp_path)
    (target / LOOP).unlink()
    _put(target, LOOP + "/inner.txt", "inner")
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert LOOP in err
    assert _snapshot(target) == before


def test_a_file_at_a_managed_parent_stops(tmp_path, capsys):
    """Breaks if a file where a managed path's folder belongs is read as "missing, write": the
    write's mkdir then raises after earlier files were already written, so a stop that must
    leave the target as it was leaves it half updated, with no record and no marker."""
    target = _installed(tmp_path)
    shutil.rmtree(target / "docs")
    _put(target, "docs", "mine\n")
    template = _new_template(tmp_path, {LOOP: _appended(LOOP)})
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, template)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "local edit" in err and SITE in err
    assert _snapshot(target) == before


def test_stops_are_named_in_sorted_order(tmp_path, capsys):
    """Breaks if the stops follow the template manifest's order rather than sorting: the same
    update would read differently depending on how the manifest happened to be written."""
    target = _installed(tmp_path)
    (target / LOOP).write_bytes(b"mine\n")
    (target / CODER).write_bytes(b"mine\n")
    template = _template_copy(tmp_path)
    record = json.loads((template / T.RECORD).read_text(encoding="utf-8"))
    record["files"] = dict(reversed(list(record["files"].items())))
    assert list(record["files"]).index(CODER) < list(record["files"]).index(LOOP)
    (template / T.RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    capsys.readouterr()

    rc = _update(target, template)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert err.index(LOOP) < err.index(CODER)


def _coder_change(tmp_path):
    new, old_line, new_line = _one_line_changed((REPO / CODER).read_bytes())
    return _new_template(tmp_path, {CODER: new}), new, old_line, new_line


def test_a_protected_change_prints_its_diff_and_stops(tmp_path, capsys):
    """Breaks if a change to an agent definition is written without the owner seeing its exact
    text first, or stops without telling the owner which flag lets it through."""
    target = _installed(tmp_path)
    template, _, old_line, new_line = _coder_change(tmp_path)
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, template)

    out = capsys.readouterr()
    assert rc == 1, out.err
    lines = out.out.splitlines()
    assert f"--- a/{CODER}" in lines
    assert f"+++ b/{CODER}" in lines
    assert "-" + old_line in lines
    assert "+" + new_line in lines
    assert f"--approve {CODER}" in out.err
    assert _snapshot(target) == before


def test_a_protected_change_is_written_with_its_approval(tmp_path, capsys):
    """Breaks if the owner's approval does not let the change through, which would leave a
    protected file frozen at its old version for ever."""
    target = _installed(tmp_path)
    template, new, _, _ = _coder_change(tmp_path)
    capsys.readouterr()

    rc = _update(target, template, CODER)

    assert rc == 0, capsys.readouterr().err
    assert (target / CODER).read_bytes() == new
    assert (target / T.MARKER).exists()


def test_an_approval_covers_only_its_own_path(tmp_path, capsys):
    """Breaks if approving one file approves every pending one: the owner saw one diff and would
    have approved many."""
    target = _installed(tmp_path)
    template = _new_template(
        tmp_path,
        {
            CODER: _one_line_changed((REPO / CODER).read_bytes())[0],
            GUARDED_TEST: _appended(GUARDED_TEST, "\n# changed\n"),
        },
    )
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, template, CODER)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert GUARDED_TEST in err
    assert _snapshot(target) == before


@pytest.mark.parametrize("case", ["path not protected", "protected path unchanged"])
def test_an_approval_with_no_pending_change_is_refused(tmp_path, capsys, case):
    """Breaks if a mistyped or stale approval is silently ignored: the owner would believe a
    change was approved, or that an approval counted, when it did nothing."""
    target = _installed(tmp_path)
    if case == "path not protected":
        template = _new_template(tmp_path, {LOOP: _appended(LOOP)})
        path = LOOP
    else:
        template = REPO
        path = CODER
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, template, path)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert path in err
    assert _snapshot(target) == before


def test_the_diff_ignores_line_endings(tmp_path, capsys):
    """Breaks if the diff the owner approves from shows every line changed when one did: the
    checksum treats the two line endings as one file, so the diff must too."""
    target = _installed(tmp_path)
    (target / CODER).write_bytes(_flipped((target / CODER).read_bytes()))
    template, _, _, _ = _coder_change(tmp_path)
    capsys.readouterr()

    rc = _update(target, template)

    out = capsys.readouterr()
    assert rc == 1, out.err
    lines = out.out.splitlines()
    assert len([line for line in lines if line.startswith("-") and not line.startswith("---")]) == 1
    assert len([line for line in lines if line.startswith("+") and not line.startswith("+++")]) == 1


def test_a_new_protected_file_waits_for_its_approval(tmp_path, capsys):
    """Breaks if a new agent definition or test reaches a project without the owner seeing its
    text first: creating a protected file is a protected write, as replacing one is."""
    target = _installed(tmp_path)
    template = _new_template(tmp_path, {"tests/test_added.py": "def test_added():\n    pass\n"})
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, template)

    out = capsys.readouterr()
    assert rc == 1, out.err
    assert "+def test_added():" in out.out.splitlines()
    assert not (target / "tests/test_added.py").exists()
    assert _snapshot(target) == before

    rc = _update(target, template, "tests/test_added.py")

    assert rc == 0, capsys.readouterr().err
    assert (target / "tests/test_added.py").read_bytes() == b"def test_added():\n    pass\n"


# ---- update: what it never writes, and the merges ------------------------------


def test_seeds_and_the_project_settings_are_never_written(tmp_path, capsys):
    """Breaks if update writes a seed, which is the project's own file from the moment install
    copies it: an edited `CLAUDE.md` would be overwritten, a deleted `SESSION.md` brought back."""
    target = _installed(tmp_path)
    (target / "CLAUDE.md").write_bytes(b"mine\n")
    (target / ".ai-context/SESSION.md").unlink()
    template = _new_template(
        tmp_path,
        {
            "CLAUDE.md": _appended("CLAUDE.md"),
            ".ai-context/SESSION.md": _appended(".ai-context/SESSION.md"),
        },
    )
    project_before = (target / T.PROJECT).read_bytes()
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    assert (target / "CLAUDE.md").read_bytes() == b"mine\n"
    assert (target / T.PROJECT).read_bytes() == project_before
    assert not (target / ".ai-context/SESSION.md").exists()


def test_allow_is_never_written(tmp_path, capsys):
    """Breaks if update grants the project a permission the owner never gave: update never writes
    `allow`, so the template's rules reach a project only through install's grant of the rows it
    ships with the list seed, and a rule the template adds later never arrives by update."""
    own = {"permissions": {"allow": ["Bash(ls)"]}}
    target = _installed(tmp_path, {T.SETTINGS: json.dumps(own, indent=2) + "\n"})
    granted = json.loads((target / T.SETTINGS).read_bytes())["permissions"]["allow"]
    settings = _template_settings()
    settings["permissions"]["allow"] = ["Bash(echo template)"]
    settings["permissions"]["deny"].append("Bash(a new deny)")
    template = _new_template(tmp_path, {T.SETTINGS: json.dumps(settings, indent=2)})
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    written = json.loads((target / T.SETTINGS).read_bytes())
    assert written["permissions"]["allow"] == granted
    assert "Bash(a new deny)" in written["permissions"]["deny"]


def test_settings_are_merged_again(tmp_path, capsys):
    """Breaks if update does not re-run the merge, so a new guard never reaches an installed
    project, or if the merge drops an entry the project already held."""
    target = _installed(tmp_path)
    before = json.loads((target / T.SETTINGS).read_bytes())
    settings = _template_settings()
    settings["permissions"]["deny"].append("Bash(a new deny)")
    settings["env"]["NEW_KEY"] = "1"
    template = _new_template(tmp_path, {T.SETTINGS: json.dumps(settings, indent=2)})
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    after = json.loads((target / T.SETTINGS).read_bytes())
    assert after["permissions"]["deny"] == before["permissions"]["deny"] + ["Bash(a new deny)"]
    assert after["env"] == {**before["env"], "NEW_KEY": "1"}
    assert after["hooks"] == before["hooks"]
    assert after["agent"] == before["agent"]


def test_a_settings_conflict_stops_and_names_its_key(tmp_path, capsys):
    """Breaks if update overwrites a value the project chose: a conflicting `env` key must stop
    the run and be named so the owner can resolve it by hand."""
    target = _installed(tmp_path)
    settings = json.loads((target / T.SETTINGS).read_bytes())
    settings["env"]["DISABLE_TELEMETRY"] = "0"
    (target / T.SETTINGS).write_bytes(json.dumps(settings, indent=2).encode("utf-8"))
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "env.DISABLE_TELEMETRY" in err
    assert _snapshot(target) == before


def test_misshapen_settings_stop(tmp_path, capsys):
    """Breaks if a settings file the merge cannot read crashes update or is rewritten."""
    target = _installed(tmp_path)
    (target / T.SETTINGS).write_bytes(json.dumps({"agent": 5}).encode("utf-8"))
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "agent must be a string" in err
    assert _snapshot(target) == before


def test_missing_settings_are_written_whole(tmp_path, capsys):
    """Breaks if the no-settings branch of the merge returns anything but the template's
    settings with an empty allow list: a project without a settings file would get an empty or
    partial one, or update would grant rules, which only install does."""
    target = _installed(tmp_path)
    (target / T.SETTINGS).unlink()
    capsys.readouterr()

    rc = _update(target, REPO)

    assert rc == 0, capsys.readouterr().err
    expected = _template_settings()
    expected["permissions"]["allow"] = []
    assert (target / T.SETTINGS).read_bytes() == (
        json.dumps(expected, indent=2) + "\n"
    ).encode("utf-8")


def test_the_gitignore_gains_the_new_template_lines(tmp_path, capsys):
    """Breaks if update skips the ignore-file merge, so a pattern the template adds never reaches
    an installed project."""
    target = _installed(tmp_path)
    before = (target / T.GITIGNORE).read_bytes()
    template = _new_template(tmp_path, {T.GITIGNORE: _appended(T.GITIGNORE, "new-pattern/\n")})
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    assert (target / T.GITIGNORE).read_bytes() == before + b"new-pattern/\n"


@pytest.mark.parametrize("state", ["as installed", "CRLF copy"])
def test_an_update_with_nothing_to_change_writes_nothing(tmp_path, monkeypatch, capsys, state):
    """Breaks if update rewrites identical files: the settings' layout, the project's line
    endings, the record or the marker would change under the owner for nothing."""
    target = _installed(tmp_path)
    if state == "CRLF copy":
        (target / LOOP).write_bytes(_flipped((target / LOOP).read_bytes()))
    log = _write_logged(monkeypatch)

    rc = _update(target, REPO)

    assert rc == 0, capsys.readouterr().err
    assert log == []


# ---- update: repair, versions, refusals, order ---------------------------------


@pytest.mark.parametrize(
    "kind", ["file skipped", "interpreter added", "stopped before the record"]
)
def test_a_failed_install_is_repaired(tmp_path, monkeypatch, capsys, kind):
    """Breaks if a failed install cannot be finished by update, which is the only way to finish
    it: the owner would be left with a target that install refuses and update will not mark."""
    target = _failed_install(
        tmp_path, monkeypatch, "interpreter missing" if kind == "interpreter added" else kind
    )
    if kind == "interpreter added":
        _add_interpreter(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    assert rc == 0, capsys.readouterr().err
    assert (target / T.MARKER).read_bytes() == (T.VERSION + "\n").encode("utf-8")
    recorded = json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    for rel, entry in recorded["files"].items():
        assert T.file_sha256(target / rel) == entry["sha256"], rel


def test_a_repair_without_a_record_never_writes_a_seed(tmp_path, monkeypatch, capsys):
    """Breaks if repair copies seeds as install does: it would overwrite nothing here, but it
    would make update write a class of file the project owns from the moment it is installed."""
    target = _make_repo(tmp_path, {T.PROJECT: _project_json(PY)})
    _add_interpreter(target)
    real_write = T._write_file
    calls = []

    def stop_at_second(tgt, rel, data):
        calls.append(rel)
        if len(calls) == 2:
            raise _Stop
        real_write(tgt, rel, data)

    with monkeypatch.context() as patch:
        patch.setattr(T, "_write_file", stop_at_second)
        with pytest.raises(_Stop):
            _install(target)
    assert not (target / T.RECORD).exists()
    recorded = json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    approvals = [
        rel for rel, entry in recorded["files"].items()
        if entry["protected"] and not (target / rel).exists()
    ]
    assert approvals
    capsys.readouterr()

    rc = _update(target, REPO, *approvals)

    assert rc == 0, capsys.readouterr().err
    assert (target / T.MARKER).exists()
    for rel in (".ai-context/SESSION.md", "CLAUDE.md", "pytest.ini"):
        assert not (target / rel).exists(), rel


def _set_record_version(target, version):
    record = json.loads((target / T.RECORD).read_text(encoding="utf-8"))
    record["version"] = version
    (target / T.RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def test_a_downgrade_is_refused(tmp_path, capsys):
    """Breaks if an older template overwrites the files of a newer one."""
    target = _installed(tmp_path)
    _set_record_version(target, f"{int(T.VERSION.split('.')[0]) + 1}.0.0")
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "is newer than the template" in err
    assert _snapshot(target) == before


def test_versions_compare_as_numbers(tmp_path, monkeypatch, capsys):
    """Breaks if versions compare as text, under which 0.9.0 is newer than 0.10.0 and every
    update past the ninth minor version is refused as a downgrade."""
    target = _installed(tmp_path)
    monkeypatch.setattr(T, "VERSION", "0.10.0")
    template = _new_template(tmp_path, {})
    _set_record_version(target, "0.9.0")
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    assert (target / T.MARKER).read_bytes() == b"0.10.0\n"


@pytest.mark.parametrize(
    "text",
    ["{", "[]", '{"version": "0.1.0"}', '{"version": "0.1.0", "files": []}'],
    ids=["not JSON", "a list", "no files", "files a list"],
)
def test_an_unreadable_record_is_refused(tmp_path, capsys, text):
    """Breaks if a damaged record crashes update with a traceback instead of a refusal that
    leaves the target as it was."""
    target = _installed(tmp_path)
    (target / T.RECORD).write_text(text, encoding="utf-8")
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "install record cannot be read" in err
    assert _snapshot(target) == before


def _not_a_folder(tmp_path):
    return REPO, tmp_path / "nowhere"


def _template_checkout(tmp_path):
    target = tmp_path / "checkout"
    _put(target, T.TEMPLATE_SCRIPT, "x")
    return REPO, target


def _marker_without_record(tmp_path):
    target = _installed(tmp_path)
    (target / T.RECORD).unlink()
    return REPO, target


def _stale_template(tmp_path):
    target = _installed(tmp_path)
    template = _template_copy(tmp_path)
    (template / LOOP).write_bytes((template / LOOP).read_bytes() + b"edited\n")
    return template, target


def _unruled_key(tmp_path):
    target = _installed(tmp_path)
    template = _template_copy(tmp_path)
    settings = _template_settings()
    settings["statusLine"] = {}
    (template / T.SETTINGS).write_bytes(json.dumps(settings, indent=2).encode("utf-8"))
    return template, target


def _broken_project_settings(tmp_path):
    target = _installed(tmp_path)
    (target / T.PROJECT).write_bytes(b"{}")
    return REPO, target


@pytest.mark.parametrize(
    ("build", "stem"),
    [
        (_not_a_folder, "is not a folder"),
        (_template_checkout, "is a template checkout"),
        (_marker_without_record, "holds the marker but no install record"),
        (_stale_template, "does not match its files"),
        (_unruled_key, "has no merge rule"),
        (_broken_project_settings, "project settings:"),
    ],
    ids=[
        "not a folder",
        "template checkout",
        "marker without record",
        "stale template",
        "template key with no rule",
        "project settings broken",
    ],
)
def test_each_refusal_changes_nothing(tmp_path, capsys, build, stem):
    """Breaks if any refusal writes, or if a typo in the target creates an install in a new
    folder or marks the template itself as installed: a refused update says why and changes
    nothing."""
    root, target = build(tmp_path)
    before = _snapshot(target) if target.exists() else None
    capsys.readouterr()

    rc = _update(target, root)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert stem in err, err
    if before is None:
        assert not target.exists()
    else:
        assert _snapshot(target) == before


def test_a_dropped_managed_path_is_listed_and_left(tmp_path, capsys):
    """Breaks if update deletes a file the template stopped managing, which it never does, or
    drops it silently so the owner never learns it is no longer maintained."""
    target = _installed(tmp_path)
    before = (target / SITE).read_bytes()
    template = _new_template(tmp_path, {SITE: None})
    capsys.readouterr()

    rc = _update(target, template)

    out = capsys.readouterr()
    assert rc == 0, out.err
    assert (target / SITE).read_bytes() == before
    assert SITE in out.out


def test_the_marker_is_written_last_by_update(tmp_path, monkeypatch, capsys):
    """Breaks if update marks an unchecked repair as installed: a marker that exists while the
    repair is unchecked tells the owner a broken install is finished."""
    target = _failed_install(tmp_path, monkeypatch, "file skipped")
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

    assert _update(target, REPO) == 0
    assert events[-1] == ("write", T.MARKER)
    assert events.count(("write", T.MARKER)) == 1
    last_check = max(i for i, event in enumerate(events) if event[0] == "check")
    assert last_check < len(events) - 1
    assert sorted(name for kind, name in events if kind == "check") == sorted(CHECKS)


def test_a_failed_check_after_update_leaves_no_marker(tmp_path, monkeypatch, capsys):
    """Breaks if repair marks a target whose hooks cannot start: the interpreter is missing, so
    the check fails and the owner must be told the repair is not finished."""
    target = _failed_install(tmp_path, monkeypatch, "interpreter missing")
    capsys.readouterr()

    rc = _update(target, REPO)

    err = capsys.readouterr().err
    assert rc == 3, err
    assert not (target / T.MARKER).exists()
    assert "update incomplete: no marker written" in err


def test_an_interrupted_update_is_completed_by_a_re_run(tmp_path, monkeypatch, capsys):
    """Breaks if the record is written before the files: the re-run would read every file not yet
    replaced as a local edit and stop for good."""
    target = _installed(tmp_path)
    new_loop, new_site = _appended(LOOP), _appended(SITE)
    template = _new_template(tmp_path, {LOOP: new_loop, SITE: new_site})
    real_write = T._write_file
    calls = []

    def stop_at_second(tgt, rel, data):
        calls.append(rel)
        if len(calls) == 2:
            raise _Stop
        real_write(tgt, rel, data)

    with monkeypatch.context() as patch:
        patch.setattr(T, "_write_file", stop_at_second)
        with pytest.raises(_Stop):
            _update(target, template)
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    assert (target / LOOP).read_bytes() == new_loop
    assert (target / SITE).read_bytes() == new_site
    written = json.loads((target / T.RECORD).read_text(encoding="utf-8"))
    assert written.pop("added")
    assert written == json.loads((template / T.RECORD).read_text(encoding="utf-8"))


# ---- install edges carried from the install review -------------------------------


def test_a_failed_install_says_no_marker_was_written(tmp_path, capsys):
    """Breaks if a failed install's last line, the one that tells the owner to repair with
    update, disappears."""
    target = _make_repo(tmp_path)

    assert _install(target) == 3

    assert "install incomplete: no marker written" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("target_text", "template_text", "expected"),
    [("", "A/\nA/\n", "A/\n"), ("A/\n", "A/\n", None)],
    ids=["a duplicate template pattern", "nothing missing"],
)
def test_the_gitignore_merge_edges(target_text, template_text, expected):
    """Breaks if a pattern the template repeats is appended twice, or if an ignore file with
    nothing to add is rewritten."""
    assert T.merge_gitignore(target_text, template_text) == expected


def test_collisions_are_listed_in_sorted_order(tmp_path, capsys):
    """Breaks if the collision list follows the record's order rather than sorting it: the same
    refusal would read differently on two checkouts."""
    template = _template_copy(tmp_path)
    record = json.loads((template / T.RECORD).read_text(encoding="utf-8"))
    record["files"] = dict(reversed(list(record["files"].items())))
    (template / T.RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    target = _make_repo(tmp_path, {LOOP: "mine\n", CODER: "mine\n"})

    rc = T.main(["install", str(target)], root=template)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert ".ai-context/loop.md, .claude/agents/coder.md" in err


def test_git_output_that_is_not_utf8_is_refused_not_raised(tmp_path, monkeypatch, capsys):
    """Breaks if a folder name git prints as invalid UTF-8 crashes install with a traceback
    instead of a refusal. The fake decodes the way `subprocess` does with `text=True`; it shows
    how the script decodes, not what git prints on a POSIX folder."""
    target = _make_repo(tmp_path)
    real_run = subprocess.run

    def fake_run(args, **kw):
        if "rev-parse" in args:
            stdout = b"C:/\xff\n".decode(kw["encoding"], kw.get("errors", "strict"))
            return subprocess.CompletedProcess(args, 0, stdout=stdout, stderr="")
        return real_run(args, **kw)

    monkeypatch.setattr(T.subprocess, "run", fake_run)

    rc = _install(target)

    assert rc == 1
    assert "is inside the work tree at" in capsys.readouterr().err


def test_a_seed_path_held_as_a_folder_is_left(tmp_path, capsys):
    """Breaks if the seed check asks whether the path is a file rather than whether anything is
    there: install would write into, or crash on, a folder the project owns."""
    target = _make_repo(tmp_path, {"CLAUDE.md/inner.txt": "inner"})
    _add_interpreter(target)

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err
    assert (target / "CLAUDE.md").is_dir()
    assert (target / "CLAUDE.md" / "inner.txt").read_bytes() == b"inner"


def test_the_success_line_counts_the_seeds(tmp_path, capsys):
    """Breaks if install reports a seed count different from what it wrote: the owner reads that
    line to learn how many of the project's own files were left alone."""
    target = _make_repo(tmp_path, {"CLAUDE.md": "own claude\n"})
    _add_interpreter(target)

    rc = _install(target)

    out = capsys.readouterr()
    assert rc == 0, out.err
    assert f", {len(T.SEEDS) - 1} seeds, " in out.out


@pytest.mark.parametrize("count", [6, 5], ids=["six files", "five files"])
def test_the_status_list_is_capped_at_five(tmp_path, capsys, count):
    """Breaks if the refusal floods the screen with every untracked file, or hides a file while
    saying none is hidden."""
    target = _make_repo(tmp_path, {"a.txt": "a"})
    for number in range(1, count + 1):
        _put(target, f"a{number}.txt", "x")

    rc = _install(target)

    err = capsys.readouterr().err
    assert rc == 1, err
    if count == 6:
        assert "(and 1 more)" in err
        assert "a6.txt" not in err
    else:
        assert "more)" not in err
        assert "a5.txt" in err


def test_an_absolute_interpreter_stays_absolute(tmp_path, capsys):
    """Breaks if an absolute interpreter is looked up under the target: a project whose hooks
    name one would never finish an install."""
    # The first word of the interpreter is cut at a space (the known limit of `split()`), so the
    # file must be at a path without one. `tmp_path` has one on a machine whose user name does.
    candidates = [tmp_path / "abs" / "python.exe", Path(sys.executable)]
    _put(candidates[0].parent, "python.exe", b"")
    usable = [path for path in candidates if " " not in str(path) and path.is_absolute()]
    if not usable:
        pytest.skip("no absolute file path without a space is available on this machine")
    interpreter = usable[0]
    target = _make_repo(tmp_path, {T.PROJECT: _project_json(interpreter.as_posix())})

    rc = _install(target)

    assert rc == 0, capsys.readouterr().err


@pytest.mark.parametrize(
    "name",
    [
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_OBJECT_DIRECTORY",
        "GIT_NAMESPACE",
        "GIT_PREFIX",
        "GIT_CONFIG_COUNT",
        "GIT_CONFIG_PARAMETERS",
    ],
)
def test_the_git_environment_is_cleared(monkeypatch, name):
    """Breaks if a git variable inherited from the harness can point a case's git at another
    repository: a case would pass on one machine and fail on another."""
    monkeypatch.setenv(name, "planted")

    _clear_git_environment(monkeypatch)

    assert name not in os.environ


def test_no_enclosing_repository_decides_a_case(tmp_path, capsys):
    """Breaks if the fixture's ceiling stops working, so a case would be decided by a repository
    around the test's folder: without the ceiling git reports the enclosing work tree."""
    _git(tmp_path, "init")
    plain = tmp_path / "plain"
    plain.mkdir()

    rc = _install(plain)

    err = capsys.readouterr().err
    assert rc == 1, err
    assert "is not a git work tree" in err


def _commit_all(target):
    """Commit every change in the work tree, staging each path by name (never `add -A`, `.` or
    `-u`)."""
    status = subprocess.run(
        ["git", "-C", str(target), "status", "--porcelain", "-z", "--untracked-files=all"],
        check=True,
        capture_output=True,
    ).stdout.decode("utf-8")
    paths = [entry[3:] for entry in status.split("\x00") if entry]
    if not paths:
        return
    _git(target, "add", "--", *paths)
    _git(target, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "-m", "step")


def _record_of(target):
    return json.loads((target / T.RECORD).read_text(encoding="utf-8"))


def test_update_keeps_the_held_paths(tmp_path, capsys):
    """Breaks if update drops what install recorded as held: the rewritten record would hand the
    project's own file to the next uninstall, which would delete it."""
    held = (REPO / LOOP).read_bytes()
    target = _installed(tmp_path, {LOOP: held})
    assert _record_of(target)["added"]["held"] == [LOOP]
    template = _new_template(tmp_path, {SITE: (REPO / SITE).read_bytes() + b"changed\n"})
    capsys.readouterr()

    assert _update(target, template) == 0

    assert _record_of(target)["added"]["held"] == [LOOP]
    _commit_all(target)
    assert T.main(["uninstall", str(target), "--apply"]) == 0
    assert (target / LOOP).read_bytes() == held


def test_update_records_a_newly_managed_path_the_project_held(tmp_path, capsys):
    """Breaks if a file a newer template starts to manage, which the project already held with
    that content, is not recorded as held: the next uninstall would delete the project's own
    file, the loss the held list exists to prevent."""
    new = ".ai-context/a-new.md"
    target = _installed(tmp_path, {LOOP: (REPO / LOOP).read_bytes(), new: b"new\n"})
    template = _new_template(tmp_path, {new: b"new\n"})
    assert new in json.loads((template / T.RECORD).read_text(encoding="utf-8"))["files"]
    capsys.readouterr()

    rc = _update(target, template)

    assert rc == 0, capsys.readouterr().err
    assert _record_of(target)["added"]["held"] == [new, LOOP]
    assert (target / new).read_bytes() == b"new\n"


def test_update_refuses_a_record_without_held(tmp_path, capsys):
    """Breaks if update reads a record with no `held` as an empty list and rewrites it: the
    project's files that install left alone would then be handed to uninstall."""
    target = _installed(tmp_path)
    record = _record_of(target)
    del record["added"]["held"]
    (target / T.RECORD).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", "utf-8")
    before = _snapshot(target)
    capsys.readouterr()

    rc = _update(target, REPO)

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


def test_a_partly_present_hook_group_adds_only_the_missing_hooks():
    """Breaks if a hook the project already has is added a second time, so the hook runs twice."""
    have = {"type": "command", "command": "A"}
    missing = {"type": "command", "command": "B", "timeout": 5}
    target = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [have]}]}}
    template = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [have, missing]}]}}

    merged, conflicts = T.merge_settings(target, template)

    assert conflicts == []
    assert merged["hooks"]["PreToolUse"] == [
        {"matcher": "Bash", "hooks": [have]},
        {"matcher": "Bash", "hooks": [missing]},
    ]
