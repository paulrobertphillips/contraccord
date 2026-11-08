"""The project settings reader: every kind of broken file is refused with a message naming it.

The reader is loaded by file path, as its consumers must load it (the hook runs the guard with the
guard's own folder on `sys.path`, so a bare import would not resolve). Every failure is asserted
by exact equality on the message: the messages hold Windows paths, which a pattern would misread.
The planted second project shares no value with this repository, so a reader that returned this
repository's values regardless of input could not pass.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
READER = REPO / ".ai-context" / "tools" / "project-settings" / "project_settings.py"


def _load_module(path: Path, name: str = "project_settings_under_test"):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    # Registered for convenience only: the reader does not need it, and the bare-load test
    # below proves a load without it works.
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


mod = _load_module(READER)

PLANTED = {
    "code_dirs": ["src", "scripts"],
    "interpreter": "python3",
    "approver": "Ada",
    "invariants_heading": "## Rules",
    "strategist_documents": ["notes/", "GUIDE.md"],
}


def _plant(tmp_path: Path, data) -> Path:
    path = tmp_path / "project.json"
    path.write_bytes(json.dumps(data).encode("utf-8"))
    return path


def _refusal(path: Path) -> str:
    with pytest.raises(mod.ProjectSettingsError) as info:
        mod.load(path)
    return str(info.value)


def test_valid_file_loads_to_exact_values(tmp_path):
    """A reader that dropped, reordered or mistyped a field hands consumers the wrong setting."""
    got = mod.load(_plant(tmp_path, PLANTED))
    assert got == mod.ProjectSettings(
        code_dirs=("src", "scripts"),
        interpreter="python3",
        approver="Ada",
        invariants_heading="## Rules",
        strategist_documents=("notes/", "GUIDE.md"),
    )


def test_default_path_follows_the_readers_own_location(tmp_path):
    """If the default came from the working directory, the guard would read whichever file
    happens to sit there, or none, depending on where the editor launched it."""
    tool_dir = tmp_path / ".ai-context" / "tools" / "project-settings"
    tool_dir.mkdir(parents=True)
    copy = tool_dir / "project_settings.py"
    shutil.copyfile(READER, copy)
    (tmp_path / ".ai-context" / "project.json").write_bytes(json.dumps(PLANTED).encode("utf-8"))
    copied = _load_module(copy, "project_settings_copy_under_test")
    assert copied.load() == copied.ProjectSettings(
        code_dirs=("src", "scripts"),
        interpreter="python3",
        approver="Ada",
        invariants_heading="## Rules",
        strategist_documents=("notes/", "GUIDE.md"),
    )


def test_reader_loads_by_bare_path_without_registering_in_sys_modules(tmp_path):
    """The guard loads the reader with only these three calls. If the reader needed its module
    registered first, that load would crash with AttributeError, outside ProjectSettingsError,
    and the hook would exit with something other than a refusal: the edit goes through
    unguarded."""
    name = "project_settings_bare_load_under_test"
    assert name not in sys.modules
    spec = importlib.util.spec_from_file_location(name, READER)
    bare = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bare)
    assert name not in sys.modules
    assert bare.load(_plant(tmp_path, PLANTED)) == bare.ProjectSettings(
        code_dirs=("src", "scripts"),
        interpreter="python3",
        approver="Ada",
        invariants_heading="## Rules",
        strategist_documents=("notes/", "GUIDE.md"),
    )


def test_default_path_is_the_settings_file_beside_the_rules():
    """A default that climbs the wrong number of folders reads a file that does not exist."""
    assert mod.DEFAULT_PATH == REPO / ".ai-context" / "project.json"


def test_real_file_loads():
    """The committed settings file must be one the reader accepts, or every consumer refuses."""
    assert isinstance(mod.load(), mod.ProjectSettings)


@pytest.mark.parametrize("kind", ["missing", "directory"])
def test_unreadable_path_is_refused(tmp_path, kind):
    """A missing file and a directory raise different OSErrors; both must end as the one
    refusal, or a consumer catching only the reader's exception would crash."""
    path = tmp_path / "absent.json" if kind == "missing" else tmp_path
    assert _refusal(path) == f"project settings: cannot read {path}"


@pytest.mark.parametrize(
    "raw, line, column",
    [
        (b"", 1, 1),
        (b"{", 1, 2),
        (b'{"code_dirs": ["src"]\n"interpreter": "python3"}', 2, 1),
    ],
)
def test_not_json_is_refused_with_position(tmp_path, raw, line, column):
    """A half-edited file must point at where it broke, and must not escape as a decode error."""
    path = tmp_path / "project.json"
    path.write_bytes(raw)
    assert _refusal(path) == (
        f"project settings: {path} is not valid JSON: line {line}, column {column}"
    )


def test_not_utf8_is_refused(tmp_path):
    """Bad bytes raise a decode error that is not a JSON error; it must still be the one
    refusal."""
    path = tmp_path / "project.json"
    path.write_bytes(b'{"a": "\xff"}')
    assert _refusal(path) == f"project settings: {path} is not valid JSON: not UTF-8 at byte 7"


def test_top_level_must_be_an_object(tmp_path):
    """A list at the top would otherwise be reported as a missing key, hiding the real fault."""
    path = tmp_path / "project.json"
    path.write_bytes(b"[]")
    assert _refusal(path) == f"project settings: {path} must hold a JSON object, got list"


@pytest.mark.parametrize("key", list(PLANTED))
def test_missing_key_is_named(tmp_path, key):
    """A missing key must be named; a guard run on a partial file would otherwise guess."""
    data = {k: v for k, v in PLANTED.items() if k != key}
    path = _plant(tmp_path, data)
    assert _refusal(path) == f"project settings: {path} has no key {key!r}"


@pytest.mark.parametrize(
    "value, expected_tail",
    [
        ("src", "'code_dirs' must be a non-empty list of non-empty strings, got 'src'"),
        ([], "'code_dirs' must be a non-empty list of non-empty strings, got []"),
        (None, "'code_dirs' must be a non-empty list of non-empty strings, got None"),
        (["src", 5], "'code_dirs[1]' must be a non-empty string, got 5"),
        (["src", ""], "'code_dirs[1]' must be a non-empty string, got ''"),
    ],
)
def test_code_dirs_wrong_is_refused(tmp_path, value, expected_tail):
    """A bare string would be split into letters as folders, an empty list would protect
    nothing, and a bad item would match nothing; each must be refused by name."""
    path = _plant(tmp_path, {**PLANTED, "code_dirs": value})
    assert _refusal(path) == f"project settings: {path}: {expected_tail}"


@pytest.mark.parametrize("key", ["interpreter", "approver", "invariants_heading"])
@pytest.mark.parametrize("value, shown", [(5, "5"), ("", "''"), (None, "None")])
def test_scalar_wrong_is_refused(tmp_path, key, value, shown):
    """A present key with null or a wrong type is a wrong value, not an absent key; the
    message must say which, since the fix differs."""
    path = _plant(tmp_path, {**PLANTED, key: value})
    assert _refusal(path) == (
        f"project settings: {path}: {key!r} must be a non-empty string, got {shown}"
    )


def test_unknown_key_is_refused(tmp_path):
    """A key nothing reads is a setting that silently does nothing."""
    path = _plant(tmp_path, {**PLANTED, "colour": "blue"})
    assert _refusal(path) == f"project settings: {path} has an unknown key 'colour'"


def test_first_unknown_key_in_sorted_order_is_named(tmp_path):
    """The message must not depend on the order the keys sit in the file."""
    path = _plant(tmp_path, {**PLANTED, "zeta": 1, "alpha": 1})
    assert _refusal(path) == f"project settings: {path} has an unknown key 'alpha'"


@pytest.mark.parametrize("value", ["notes", None])
def test_strategist_documents_wrong_type_is_refused(tmp_path, value):
    """A bare string would be split into one-letter entries that each pass, and so would list
    five files nobody named; anything that is not a list must be refused as a whole."""
    path = _plant(tmp_path, {**PLANTED, "strategist_documents": value})
    assert _refusal(path) == (
        f"project settings: {path}: 'strategist_documents' must be a list of non-empty "
        f"strings, got {value!r}"
    )


def test_strategist_documents_may_be_empty(tmp_path):
    """A project may allow its strategist nothing beyond the development system's own files;
    refusing the empty list would force it to invent an entry, which only widens access."""
    got = mod.load(_plant(tmp_path, {**PLANTED, "strategist_documents": []}))
    assert got.strategist_documents == ()


@pytest.mark.parametrize("bad", [5, ""])
def test_strategist_documents_entry_wrong_type_is_refused(tmp_path, bad):
    """An integer entry would crash the later checks outside the reader's one exception, and an
    empty entry would be read as the whole repository; each must be refused by its own message."""
    path = _plant(tmp_path, {**PLANTED, "strategist_documents": ["notes/", bad]})
    assert _refusal(path) == (
        f"project settings: {path}: 'strategist_documents[1]' must be a non-empty string, "
        f"got {bad!r}"
    )


@pytest.mark.parametrize(
    "bad, reason, segment",
    [
        pytest.param(
            "notes\x0aew/", "must not hold a control character", None, id="control"
        ),
        pytest.param("notes\\x.md", "must use forward slashes", None, id="backslash"),
        pytest.param(
            "\\\\srv\\share\\notes\\", "must use forward slashes", None, id="share"
        ),
        pytest.param("C:/notes/", "must not hold a colon", None, id="drive"),
        pytest.param("C:notes/", "must not hold a colon", None, id="drive-relative"),
        pytest.param("/notes/", "must be relative to the repository", None, id="root"),
        pytest.param(
            "//notes/", "must be relative to the repository", None, id="double-root"
        ),
        pytest.param("notes/../src/", None, "..", id="dotdot-inside"),
        pytest.param("../outside/", None, "..", id="dotdot-leading"),
        pytest.param("./", None, ".", id="dot"),
        pytest.param("notes//x.md", None, "", id="empty-segment"),
    ],
)
def test_strategist_documents_entry_shape_is_refused(tmp_path, bad, reason, segment):
    """Each of these entries would let the main session edit outside the folder it was given:
    a path typed with single backslashes in the file decodes to a control character, a drive or
    a leading slash is absolute, and a parent, current or empty part climbs out of its folder or
    names the whole repository. Each is refused by a message of its own, so a check that
    dropped out is seen and not covered by its neighbour."""
    path = _plant(tmp_path, {**PLANTED, "strategist_documents": ["notes/", bad]})
    if segment is None:
        tail = f"{reason}, got {bad!r}"
    else:
        tail = f"must not hold the segment {segment!r}, got {bad!r}"
    assert _refusal(path) == f"project settings: {path}: 'strategist_documents[1]' {tail}"


def test_strategist_documents_bad_first_entry_is_refused_and_named(tmp_path):
    """A bad entry in first place, with a good one after it, must still be refused and named by
    its own position. A check that skipped the first entry or looked only at the last would let
    a lone absolute or whole-repository entry through, and a message with a fixed index would
    send the reader to the wrong line of the file."""
    bad = "C:/notes/"
    path = _plant(tmp_path, {**PLANTED, "strategist_documents": [bad, "notes/"]})
    assert _refusal(path) == (
        f"project settings: {path}: 'strategist_documents[0]' must not hold a colon, "
        f"got {bad!r}"
    )


def test_strategist_documents_accepts_files_and_folders(tmp_path):
    """A name that merely starts with a dot is not the current-folder part, and a folder's own
    trailing slash is not an empty part; refusing either would reject a legitimate hidden
    folder, a nested folder or a plain file."""
    listed = [".hidden/", "a/b/", "a/b.md", "GUIDE.md"]
    got = mod.load(_plant(tmp_path, {**PLANTED, "strategist_documents": listed}))
    assert got.strategist_documents == tuple(listed)


def test_misspelled_key_is_named_not_its_twin_reported_missing(tmp_path):
    """The unknown-key check runs before the key checks: otherwise a typo is reported as
    the correct key missing, and the typo itself is never named."""
    data = {("approvr" if k == "approver" else k): v for k, v in PLANTED.items()}
    path = _plant(tmp_path, data)
    assert _refusal(path) == f"project settings: {path} has an unknown key 'approvr'"
