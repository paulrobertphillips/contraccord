"""The project's settings file, and the one reader every consumer loads it through.

`.ai-context/project.json` holds the few values of the development system that belong to the
project rather than to the rules. Every consumer reads it through `load()` here, so the format and
the refusal of a broken file are settled once.

The keys, all required, and no others:

- `code_dirs`: the project's code folders, relative to the repository root, that the strategist
  may not edit. A non-empty list of non-empty strings.
- `interpreter`: the command that starts the project's Python, as written at the start of hook
  commands and tool commands.
- `approver`: the name written before the date in an owner's approval, as `<approver>, YYYY-MM-DD`.
- `invariants_heading`: the text that the `CLAUDE.md` heading opening the numbered invariants
  starts with.
- `strategist_documents`: the project's own files and folders, beyond the development system's
  own, that the main session may edit. Each is a path relative to the repository root written with
  forward slashes; a folder ends `/`, a file does not, and the reader tells them apart by that
  alone, never by looking at disk. Checked for shape here, because an entry that climbs out of its
  folder (`notes/../src/`) or names the whole repository (`./`) would open code to the main session
  once a guard reads the list. A control character is refused because a path written with single
  backslashes in the JSON file decodes to one (a backslash before `n` is a line feed) and holds no
  backslash. May be empty.

How a consumer loads this module: by file path (`importlib.util.spec_from_file_location`),
relative to the consumer's own `__file__`. A bare `import` fails when the hook runs the guard,
because Python then puts the guard's own folder, not `.ai-context/tools/`, first on `sys.path`.
A plain load (`spec_from_file_location`, `module_from_spec`, `exec_module`) is enough. The module
has no `from __future__ import annotations` on purpose: with it, the dataclass below would look
its own module up in `sys.modules`, which a plain load has not filled, and the load would crash
with `AttributeError`, outside `ProjectSettingsError`.

Every failure `load()` knows about raises `ProjectSettingsError`, so a consumer can refuse on one
narrow exception instead of a catch-all. `parse(raw, shown)` runs every check `load()` runs on bytes
already in hand, with `shown` standing where the path stands in each message; `load()` is the read
plus `parse`, so a consumer that checks proposed settings before writing them gets the same
refusals.

Limits: `code_dirs` and the three text values are checked for type only; a trailing slash, a space
in the interpreter, or a duplicated JSON key (which keeps the last value) all pass, and each
consumer decides what shape it needs. `strategist_documents` entries are checked for shape, but not
for spaces, case, duplicates, the character `0x7f` or non-ASCII, nor for naming a code folder or a
path the guard refuses by name. A folder written without its trailing slash is read as a file.
"""

import json
from dataclasses import dataclass
from pathlib import Path

# Resolved from this file's own location, never from the working directory or the environment.
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "project.json"

_KEYS = ("code_dirs", "interpreter", "approver", "invariants_heading", "strategist_documents")


class ProjectSettingsError(ValueError):
    """The settings file is missing, unreadable or malformed."""


@dataclass(frozen=True)
class ProjectSettings:
    code_dirs: tuple[str, ...]
    interpreter: str
    approver: str
    invariants_heading: str
    # No default: a reader that forgot to pass it would hand a guard an empty list silently.
    strategist_documents: tuple[str, ...]


def load(path: Path = DEFAULT_PATH) -> ProjectSettings:
    path = Path(path)
    shown = str(path)

    try:
        raw = path.read_bytes()
    except OSError as e:
        raise ProjectSettingsError(f"project settings: cannot read {shown}") from e

    return parse(raw, shown)


def parse(raw: bytes, shown: str) -> ProjectSettings:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ProjectSettingsError(
            f"project settings: {shown} is not valid JSON: line {e.lineno}, column {e.colno}"
        ) from e
    except UnicodeDecodeError as e:
        raise ProjectSettingsError(
            f"project settings: {shown} is not valid JSON: not UTF-8 at byte {e.start}"
        ) from e

    if not isinstance(data, dict):
        raise ProjectSettingsError(
            f"project settings: {shown} must hold a JSON object, got {type(data).__name__}"
        )

    # Before the key checks: a misspelled key must be named, not reported as its twin missing.
    for key in sorted(data):
        if key not in _KEYS:
            raise ProjectSettingsError(f"project settings: {shown} has an unknown key {key!r}")

    for key in _KEYS:
        if key not in data:
            raise ProjectSettingsError(f"project settings: {shown} has no key {key!r}")

    code_dirs = data["code_dirs"]
    if not isinstance(code_dirs, list) or not code_dirs:
        raise ProjectSettingsError(
            f"project settings: {shown}: 'code_dirs' must be a non-empty list of non-empty "
            f"strings, got {code_dirs!r}"
        )
    for i, item in enumerate(code_dirs):
        if not isinstance(item, str) or not item:
            raise ProjectSettingsError(
                f"project settings: {shown}: 'code_dirs[{i}]' must be a non-empty string, "
                f"got {item!r}"
            )

    scalars = {}
    for key in ("interpreter", "approver", "invariants_heading"):
        value = data[key]
        if not isinstance(value, str) or not value:
            raise ProjectSettingsError(
                f"project settings: {shown}: {key!r} must be a non-empty string, got {value!r}"
            )
        scalars[key] = value

    documents = data["strategist_documents"]
    if not isinstance(documents, list):
        raise ProjectSettingsError(
            f"project settings: {shown}: 'strategist_documents' must be a list of non-empty "
            f"strings, got {documents!r}"
        )
    for i, item in enumerate(documents):
        name = f"'strategist_documents[{i}]'"
        if not isinstance(item, str) or not item:
            raise ProjectSettingsError(
                f"project settings: {shown}: {name} must be a non-empty string, got {item!r}"
            )
        if any(ord(c) < 0x20 for c in item):
            raise ProjectSettingsError(
                f"project settings: {shown}: {name} must not hold a control character, "
                f"got {item!r}"
            )
        if "\\" in item:
            raise ProjectSettingsError(
                f"project settings: {shown}: {name} must use forward slashes, got {item!r}"
            )
        if ":" in item:
            raise ProjectSettingsError(
                f"project settings: {shown}: {name} must not hold a colon, got {item!r}"
            )
        if item.startswith("/"):
            raise ProjectSettingsError(
                f"project settings: {shown}: {name} must be relative to the repository, "
                f"got {item!r}"
            )
        parts = item.split("/")
        if item.endswith("/"):
            parts = parts[:-1]
        for segment in parts:
            if segment in ("", ".", ".."):
                raise ProjectSettingsError(
                    f"project settings: {shown}: {name} must not hold the segment "
                    f"{segment!r}, got {item!r}"
                )

    return ProjectSettings(
        code_dirs=tuple(code_dirs), **scalars, strategist_documents=tuple(documents)
    )
