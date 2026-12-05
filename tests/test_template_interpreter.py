"""The interpreter: what update does with a hook group after the project changes its interpreter, and
what install asks when it cannot find the one the seed names.

Two promises. First, a project that changes its interpreter and then updates keeps each hook group
once: update replaces a hook group that install or update added and the project has not changed,
when the template's hooks for that event and matcher would otherwise be added beside it, and it
leaves every group the project wrote or edited. Uninstall then still takes every hook group back,
because the record no longer lists the group update replaced. Second, install run from a terminal
(stdin and stdout both terminals) with no `.ai-context/project.json` of the project's own and an
interpreter it cannot find walks the user through choosing one before it writes anything: it shows
the virtual environments it sees, asks, shows the change and goes on only on a yes, and every
refusal writes nothing. Run any other way, install behaves as it always did, so no run without a
terminal (an agent's shell, CI, a test) can be stopped by a prompt.

Every target is built under a temporary folder with a local `git init`; nothing reads the
network, this repository's own git state or a real project. An autouse fixture points git at an
empty config, stops it looking for a repository above the temporary folder and clears every
inherited git variable, so no case is decided by the machine's git configuration or by an
enclosing repository. No case leaves `ask` to the real terminal check except the two that
exercise it (stand-in streams, and a subprocess with its input closed).

A case that starts from the template installed and committed, with nothing of the project's
own, starts from a copy of one such target, built once for this file by the first case that
asks for it and so under that case's fixture. Each copy is the case's own, at `tmp_path`, `.git`
included. The copy carries `core.trustctime=false`, without which its first `git status` would
re-read every file. Every other case builds its own target, and every case whose subject is
install runs a real install.

This file belongs to the template repository only (its name starts `test_template_`, which the
not-shipped rule covers): it works on folders it builds itself and never on a project.
"""
import builtins
import copy
import importlib.util
import io
import json
import os
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / ".ai-context" / "tools" / "template" / "template.py"

_spec = importlib.util.spec_from_file_location("template_interpreter_test_subject", SCRIPT)
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

PY = ".venv/Scripts/python.exe"
OTHER = ".venv/bin/python"
MATCHER = "Edit|Write|NotebookEdit"
INTERPRETER_PROMPT = (
    "Interpreter for the hooks (a path in the project, an absolute path, or a command on the "
    "path; Enter to stop): "
)
CONFIRM_PROMPT = "Install with this interpreter? [y/N]: "
STOP = (
    "no interpreter chosen, so nothing was written; choose one when install asks, or name it in "
    ".ai-context/project.json and commit that file before installing"
)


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


def _put(root, rel, data):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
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


def _settings_of(target):
    return json.loads((target / T.SETTINGS).read_text(encoding="utf-8"))


def _template_settings():
    return json.loads((REPO / T.SETTINGS).read_bytes())


def _template_hooks(interpreter):
    """The hooks the template's settings hold once `interpreter` is in their commands."""
    return T.substitute_interpreter(_template_settings(), PY, interpreter)["hooks"]


def _install(target):
    return T.main(["install", str(target)], root=REPO)


def _update(target):
    return T.main(["update", str(target)], root=REPO)


def _installed(tmp_path):
    """A target that installed the template (its seed interpreter present), then committed, at
    `tmp_path/proj`: a copy of this file's one shared build, made by the first call and kept for
    the rest of the file."""
    if "source" not in _SHARED:
        source = _build_installed(Path(tempfile.mkdtemp(dir=_SHARED["base"])))
        _git(source, "config", "core.trustctime", "false")
        _SHARED["source"] = source
    target = tmp_path / "proj"
    shutil.copytree(_SHARED["source"], target)
    return target


def _build_installed(tmp_path):
    """A new repository with the seed interpreter, a real install (rc 0) and one commit of it."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)
    assert _install(target) == 0
    _commit_all(target)
    return target


def _force_remove(function, path, error):
    os.chmod(path, stat.S_IWRITE)
    function(path)


_SHARED = {}


@pytest.fixture(scope="module", autouse=True)
def _shared_build_folder(tmp_path_factory):
    """A folder for this file's one shared build (`_installed`), removed with everything in it
    after the file's last case. The build itself is made by the first case that needs it, so it
    runs under that case's git isolation; git marks its object files read-only on Windows,
    hence `_force_remove`."""
    _SHARED["base"] = tmp_path_factory.mktemp("shared-build")
    yield
    base = _SHARED["base"]
    _SHARED.clear()
    shutil.rmtree(base, onexc=_force_remove)


def _change_interpreter(target, interpreter=OTHER):
    """The project changes its interpreter by hand: the file exists, `project.json` names it."""
    _add_interpreter(target, interpreter)
    path = target / T.PROJECT
    obj = json.loads(path.read_text(encoding="utf-8"))
    obj["interpreter"] = interpreter
    path.write_bytes((json.dumps(obj, indent=2) + "\n").encode("utf-8"))
    _commit_all(target)


class _Ask:
    """A scripted `ask`: returns each answer in turn, raises one that is an exception, records
    every prompt, and answers an empty line once the script runs out."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        if not self.answers:
            return ""
        answer = self.answers.pop(0)
        if isinstance(answer, type) and issubclass(answer, BaseException):
            raise answer()
        return answer


def _never_asked(prompt):
    raise AssertionError(f"install asked a question it must not ask: {prompt!r}")


def _venv_target(tmp_path):
    """A clean work tree holding a virtual environment with only a POSIX interpreter: the seed's
    Windows path is missing, which is what starts the walkthrough."""
    target = _make_repo(tmp_path)
    _put(target, ".venv/pyvenv.cfg", "home = x\n")
    _put(target, OTHER, b"")
    return target


def _run_installed_text(capsys):
    out = capsys.readouterr().out
    marker = out.index("installed into ")
    return out[:marker], out[marker:]


# ---- F4: update replaces install's own unchanged hook group -----------------


def test_an_interpreter_change_then_update_leaves_each_hook_group_once(tmp_path, capsys):
    """Breaks if update adds the template's hook groups for the new interpreter beside install's
    own for the old one: every guard then runs twice, once on an interpreter that may be gone, for
    every adopter whose Python is not at the seed's path. Also breaks if the record keeps the group
    update replaced, which uninstall would then try to remove twice."""
    target = _installed(tmp_path)
    _change_interpreter(target)
    capsys.readouterr()

    assert _update(target) == 0

    out = capsys.readouterr().out
    after = _settings_of(target)
    assert after["hooks"] == _template_hooks(OTHER)
    assert not [
        line for line in out.splitlines() if line.startswith("no longer in the template, not removed:")
    ]
    assert _record_of(target)["added"]["settings"]["hooks"] == after["hooks"]


def test_uninstall_after_the_interpreter_update_takes_every_hook_group(tmp_path):
    """Breaks if the record after the replacement lists a group that is no longer in the file, or
    omits the one that is: uninstall then leaves a hook group behind, or leaves the settings file
    install wrote whole because something in it looks like the project's."""
    target = _installed(tmp_path)
    _change_interpreter(target)
    assert _update(target) == 0
    _commit_all(target)

    assert T.main(["uninstall", str(target), "--apply"]) == 0

    assert not (target / T.SETTINGS).exists()


def test_a_project_group_with_the_same_matcher_is_kept(tmp_path):
    """Breaks if update replaces any group of the matcher the template adds to, not only the group
    install recorded: a project's own `PreToolUse` guard on the same matcher would be deleted."""
    own = {"matcher": MATCHER, "hooks": [{"type": "command", "command": "echo mine"}]}
    target = _make_repo(
        tmp_path, {T.SETTINGS: json.dumps({"hooks": {"PreToolUse": [own]}}, indent=2) + "\n"}
    )
    _add_interpreter(target)
    assert _install(target) == 0
    _commit_all(target)
    _change_interpreter(target)

    assert _update(target) == 0

    new = _template_hooks(OTHER)["PreToolUse"][0]
    assert _settings_of(target)["hooks"]["PreToolUse"] == [own, new]


def test_an_edited_install_group_is_left_and_reported(tmp_path, capsys):
    """Breaks if update replaces an install group the project has changed: the project's added
    command would be deleted. The edited group must stay as edited, the new one follow it, and the
    old one be reported as no longer in the template, once."""
    target = _installed(tmp_path)
    settings = _settings_of(target)
    settings["hooks"]["PreToolUse"][0]["hooks"].append({"type": "command", "command": "echo mine"})
    edited = copy.deepcopy(settings["hooks"]["PreToolUse"][0])
    _put(target, T.SETTINGS, json.dumps(settings, indent=2) + "\n")
    _change_interpreter(target)
    capsys.readouterr()

    assert _update(target) == 0

    out = capsys.readouterr().out
    groups = _settings_of(target)["hooks"]["PreToolUse"]
    assert groups == [edited, _template_hooks(OTHER)["PreToolUse"][0]]
    reports = [line for line in out.splitlines() if f"hooks.PreToolUse {MATCHER}" in line]
    assert reports == [
        f"no longer in the template, not removed: {T.SETTINGS} hooks.PreToolUse {MATCHER}"
    ]


def _g(matcher, command):
    return {"matcher": matcher, "hooks": [{"type": "command", "command": command}]}


_A = _g("m1", "old a")
_B = _g("m2", "old b")
_X = _g("m1", "old x")
_N = _g("m1", "new")


@pytest.mark.parametrize(
    "parsed, merged, recorded, want_base, want_replaced",
    [
        pytest.param(
            {"hooks": {"E": [_A]}},
            {"hooks": {"E": [_A]}},
            {"E": [_A]},
            {"hooks": {"E": [_A]}},
            {},
            id="nothing appended",
        ),
        pytest.param(
            {"hooks": {"E": [_A, _B]}},
            {"hooks": {"E": [_A, _B, _N]}},
            {"E": [_A, _B]},
            {"hooks": {"E": [_B]}},
            {"E": [_A]},
            id="other matcher kept",
        ),
        pytest.param(
            {"hooks": {"E1": [_A], "E2": [_X]}},
            {"hooks": {"E1": [_A, _N], "E2": [_X, _N]}},
            {"E1": [_A, _X]},
            {"hooks": {"E1": [], "E2": [_X]}},
            {"E1": [_A]},
            id="other event's record",
        ),
        pytest.param(
            {"hooks": {"E1": [_A], "E2": [_X]}},
            {"hooks": {"E1": [_A, _N], "E2": [_X]}},
            {"E1": [_A], "E2": [_X]},
            {"hooks": {"E1": [], "E2": [_X]}},
            {"E1": [_A]},
            id="other event's append",
        ),
    ],
)
def test_without_replaced_takes_only_what_it_should(
    parsed, merged, recorded, want_base, want_replaced
):
    """Breaks if the helper takes out a group that is not recorded under its own event, whose
    matcher the template is not adding to in that event, or when nothing is appended: each wrong
    removal deletes a group the project or another event owns. Also breaks if it edits its inputs."""
    before = copy.deepcopy((parsed, merged, recorded))

    base, replaced = T._without_replaced(parsed, merged, recorded)

    assert (base, replaced) == (want_base, want_replaced)
    assert (parsed, merged, recorded) == before


# ---- the terminal step ------------------------------------------------------


def test_a_terminal_install_writes_the_chosen_interpreter(tmp_path, capsys):
    """Breaks if the walkthrough shows or asks anything other than what the user is promised, or if
    the answer is not what install then writes and checks: the seed, the hooks and the record must
    all carry the chosen interpreter, or the install fails its own check on the seed's."""
    target = _venv_target(tmp_path)
    ask = _Ask(OTHER, "y")

    rc = T.main(["install", str(target)], root=REPO, ask=ask)

    shown, _ = _run_installed_text(capsys)
    assert rc == 0
    assert ask.prompts == [INTERPRETER_PROMPT, CONFIRM_PROMPT]
    assert shown == (
        f"The hooks need a Python interpreter. The seed names {PY}, which is neither a file in "
        f"{target} nor a command on the path.\n"
        f"Virtual environments found in {target}:\n"
        f"  {OTHER}\n"
        f'Install will write .ai-context/project.json with "interpreter": "{OTHER}", and the '
        "hooks will run:\n"
        f"  {OTHER} .ai-context/tools/session-start/session_start.py\n"
        f"  {OTHER} .ai-context/tools/strategist-edit-guard/strategist_edit_guard.py\n"
    )
    assert json.loads((target / T.PROJECT).read_text(encoding="utf-8"))["interpreter"] == OTHER
    assert _settings_of(target)["hooks"] == _template_hooks(OTHER)
    assert (target / T.MARKER).exists()
    assert _record_of(target)["added"]["seeds"][T.PROJECT] == T.file_sha256(target / T.PROJECT)


def test_a_terminal_install_with_no_virtual_environment(tmp_path, monkeypatch, capsys):
    """Breaks if a folder that is not a virtual environment is listed as one (a folder is one only
    when it holds `pyvenv.cfg`), or if a bare command on the path is refused as an answer."""
    target = _make_repo(tmp_path, {"env/bin/python": ""})
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / ("fakepy.exe" if os.name == "nt" else "fakepy")
    fake.write_bytes(b"")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])
    ask = _Ask("fakepy", "yes")

    rc = T.main(["install", str(target)], root=REPO, ask=ask)

    shown, _ = _run_installed_text(capsys)
    assert rc == 0
    assert shown == (
        f"The hooks need a Python interpreter. The seed names {PY}, which is neither a file in "
        f"{target} nor a command on the path.\n"
        f"No virtual environment was found at the top of {target}.\n"
        'Install will write .ai-context/project.json with "interpreter": "fakepy", and the '
        "hooks will run:\n"
        "  fakepy .ai-context/tools/session-start/session_start.py\n"
        "  fakepy .ai-context/tools/strategist-edit-guard/strategist_edit_guard.py\n"
    )


def test_the_terminal_step_asks_only_when_the_interpreter_is_missing(tmp_path):
    """Breaks if install asks a user whose interpreter is already found: every ordinary install
    from a terminal would be held up by a question with nothing to decide."""
    target = _make_repo(tmp_path)
    _add_interpreter(target)

    assert T.main(["install", str(target)], root=REPO, ask=_never_asked) == 0


_PROJECT_ONLY = "the interpreter {!r} is neither a file in the target nor a command on the path"


def _refusal_cases():
    # Built here, not in the decorator, because the backslashed path needs the case's own target.
    return [
        pytest.param([""], STOP, id="empty answer"),
        pytest.param([EOFError], STOP, id="end of input at the first prompt"),
        pytest.param(["BACKSLASH"], "BACKSLASH", id="backslash"),
        pytest.param(["missing/python"], _PROJECT_ONLY.format("missing/python"), id="not found"),
        pytest.param([OTHER, "n"], STOP, id="confirmation no"),
        pytest.param([OTHER, ""], STOP, id="confirmation empty"),
        pytest.param([OTHER, EOFError], STOP, id="end of input at the confirmation"),
    ]


@pytest.mark.parametrize("answers, message", _refusal_cases())
def test_each_terminal_refusal_writes_nothing(tmp_path, capsys, answers, message):
    """Breaks if a refused walkthrough changes the target, `.git` included, or raises instead of
    refusing: the user must be able to run install again with nothing to clean up, and an empty
    answer, a backslash, an unfound interpreter, anything but a yes and the end of input are each
    a refusal with its own reason."""
    target = _venv_target(tmp_path)
    backslashed = str(target / ".venv" / "bin" / "python").replace("/", chr(92))
    answers = [backslashed if answer == "BACKSLASH" else answer for answer in answers]
    if message == "BACKSLASH":
        message = f"the interpreter {backslashed!r} holds a backslash; write it with forward slashes"
    before = _snapshot(target)

    rc = T.main(["install", str(target)], root=REPO, ask=_Ask(*answers))

    assert rc == 1
    assert _snapshot(target) == before
    assert f"install refused: {message}" in capsys.readouterr().err.splitlines()


def test_a_projects_own_interpreter_is_never_rewritten(tmp_path, capsys):
    """Breaks if the walkthrough offers to change a `project.json` the project wrote: install would
    overwrite the project's own file, or ask a question whose answer it cannot act on."""
    target = _make_repo(
        tmp_path,
        {T.PROJECT: json.dumps(
            {
                "code_dirs": ["src"],
                "interpreter": "nowhere/python",
                "approver": "Owner",
                "invariants_heading": "## Invariants",
                "strategist_documents": [],
            },
            indent=2,
        ) + "\n"},
    )
    before = _snapshot(target)

    rc = T.main(["install", str(target)], root=REPO, ask=_never_asked)

    assert rc == 1
    assert _snapshot(target) == before
    assert (
        "install refused: the interpreter 'nowhere/python' named in .ai-context/project.json is "
        "neither a file in the target nor a command on the path; install does not change that "
        'file: set its "interpreter", commit it, and run install again'
    ) in capsys.readouterr().err.splitlines()


def test_without_a_terminal_install_behaves_as_before(tmp_path, monkeypatch):
    """Breaks if install reads the user's input when it was given no `ask`: a run with no terminal
    would stop at a prompt, or fail on a closed input, instead of writing, failing its check with
    exit 3 and leaving the record that update repairs."""
    def refuse(*args, **kwargs):
        raise AssertionError("install read input without a terminal")

    monkeypatch.setattr(builtins, "input", refuse)
    target = _make_repo(tmp_path)

    rc = T.main(["install", str(target)], root=REPO)

    assert rc == 3
    assert (target / T.RECORD).exists()
    assert not (target / T.MARKER).exists()


class _Stream(io.StringIO):
    def __init__(self, text, tty):
        super().__init__(text)
        self._tty = tty

    def isatty(self):
        return self._tty


@pytest.mark.parametrize(
    "stdin_tty, stdout_tty, asks",
    [(True, True, True), (False, True, False), (True, False, False), (False, False, False)],
)
def test_a_terminal_needs_both_streams(monkeypatch, stdin_tty, stdout_tty, asks):
    """Breaks if either stream alone decides: on Windows a closed input (`NUL`) claims to be a
    terminal, and an agent's shell has a terminal-like input with a piped output, so a test of
    one stream lets a prompt reach a run that nobody is typing into."""
    monkeypatch.setattr(sys, "stdin", _Stream("", stdin_tty))
    monkeypatch.setattr(sys, "stdout", _Stream("", stdout_tty))

    ask = T._terminal_ask()

    assert (ask is input) if asks else (ask is None)


def test_the_script_run_from_a_terminal_walks_through(tmp_path, monkeypatch):
    """Breaks if the script's entry point does not hand the terminal check to `main`: every
    function would work and a user running the script would still never be asked."""
    target = _venv_target(tmp_path)

    with monkeypatch.context() as patched:
        patched.setattr(sys, "argv", [str(SCRIPT), "install", str(target)])
        patched.setattr(sys, "stdin", _Stream(f"{OTHER}\ny\n", True))
        patched.setattr(sys, "stdout", _Stream("", True))
        with pytest.raises(SystemExit) as stopped:
            runpy.run_path(str(SCRIPT), run_name="__main__")

    assert stopped.value.code == 0
    assert json.loads((target / T.PROJECT).read_text(encoding="utf-8"))["interpreter"] == OTHER


def test_the_script_without_a_terminal_does_not_wait(tmp_path):
    """Breaks if a run with no terminal reaches a prompt: an agent's shell or a build would hang.
    On Windows a closed input still claims to be a terminal, so this case is decided by the output
    half of the check, which is why it runs the script itself with its input closed."""
    target = _make_repo(tmp_path)

    done = subprocess.run(
        [sys.executable, str(SCRIPT), "install", str(target)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert done.returncode == 3, done.stderr
    assert "Interpreter for the hooks" not in done.stdout
