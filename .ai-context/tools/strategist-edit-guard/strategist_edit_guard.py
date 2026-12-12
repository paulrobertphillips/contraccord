"""PreToolUse hook: refuse the architecture-strategist's Edit, Write and NotebookEdit on anything
inside the repository that is not a listed document.

This is the second layer under the role boundary. The rule is the prose in
.claude/agents/architecture-strategist.md ("Role boundaries"): the strategist never modifies
code, tests, scripts, agent definitions or the harness settings. That prose names the documents
the strategist may edit only by pointing at the two lists below, so they are written once. This
script makes the rule mechanical: it exits 2, with the reason on stderr, when the payload names
the strategist and the target is inside the repository but matches none of two lists:

- GENERIC_DOCUMENTS, written in this script: the development system's own documents, and the
  folders of ideas, templates and commands. Under tasks/ it also allows a Markdown file, and a
  file named exactly _ai_session_id.log, because the loop has the strategist append to the
  session log; a script or any other type under tasks/ is refused.
- strategist_documents in .ai-context/project.json: the project's own files and folders. An entry
  ending in "/" is a folder and matches everything under it; any other entry is a file and
  matches only that file.

A path outside the repository passes, as it always did: the strategist's memory and scratch
space are not the repository. Nothing inside it is open by default, so a folder a project adds
stays refused until the project lists it, and no list of code folders is kept.

Two names are written in this script and refused before the settings are read, so a broken or
emptied settings file cannot open them, and a project entry cannot either: the settings file
itself, which holds the project's list, and everything under .ai-context/tools/, which holds this
guard and the tools it is approved to run.

The harness runs this script, not the strategist, so it is not a row on the approved-tools
list, the same as the session-start id printer.

Fail open on what cannot identify the strategist: an unreadable payload, a payload that is not an
object, or one with no agent_type passes, because without agent_type this script cannot tell the
strategist from a coder, and refusing would block the work path. Fail closed for the strategist
alone: once the payload names it, a target path this script cannot read as an absolute path is
refused, so a renamed field cannot quietly turn the guard off. It also fails closed when the
settings cannot be loaded, and only then: the settings are read after the strategist is
identified and the path is placed inside the repository, so a broken file never blocks another
agent or an edit outside the repository.

A path is absolute in the form of the root this script guards: a root starting with "/" is
POSIX and a path is absolute when it starts with "/"; any other root is Windows and a path is
absolute when it has a drive or share followed by a separator. On a POSIX root, a path that
begins with exactly two slashes is read as one slash, as Linux and macOS open it; POSIX leaves
that prefix to the implementation, and where an implementation gives it another meaning the path
names a file outside the repository, so reading it as one slash can only refuse more than needed,
never less.

It exits 2 only on a refusal. There is no argparse (it exits 2 on a usage error), no argv and no
environment read. There is one catch-all except, around getting the settings, and it refuses.
A crash anywhere else surfaces as a hook error; what the harness then does with the edit is the
documented hook rule and is not measured here.

Limits, stated so the guard is not trusted past its reach:
- Bash and scripts that write files, and any file-writing tool other than the three.
- A path outside the repository passes, including an extended-length ("\\\\?\\"), device
  ("\\\\.\\") or UNC spelling of a path inside it, which this script reads as outside.
- 8.3 short names, and junctions or links inside a listed folder that lead elsewhere.
- A listed folder admits a file of any type: a script under .claude/commands/ passes.
- The whole path is casefolded, in both forms. For a refusal that only ever refuses more. For a
  listed path it means that, on a case-sensitive file system, a spelling that differs only in
  case passes though it can name a different file, and that characters casefold maps together
  (the German sharp s and "ss") match each other.
- On Windows, an alternate data stream whose name ends ".md" (tasks/t/a.py:x.md) passes the
  Markdown rule. The harness's Write was measured to fail on such a name (EINVAL). It can leave
  an empty base file behind. What Edit and NotebookEdit do with such a name is not measured.
- Trailing-dot and trailing-space names and the "::$DATA" suffix reach the same file on Windows;
  they are refused, as unlisted.
- An entry of the project's list is matched as written, so an entry with a space in it matches
  nothing.
"""

import importlib.util
import json
import ntpath
import posixpath
import sys
from pathlib import Path

STRATEGIST = "architecture-strategist"
SETTINGS_REL = ".ai-context/project.json"
# The strategist could otherwise edit this guard and the tools it is approved to run.
TOOLS_DIR = ".ai-context/tools"
# Entries ending "/" are folders; the rest are files. The tasks/ rule is code, not an entry,
# because it is the one rule that looks at a file's type.
GENERIC_DOCUMENTS = (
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
TASKS_DIR = "tasks"
SESSION_LOG = "_ai_session_id.log"
PATH_FIELDS = {"Edit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}
ROOT = str(Path(__file__).resolve().parents[3])
READER = Path(__file__).resolve().parents[1] / "project-settings" / "project_settings.py"
# The file the guard reads is the file it refuses, named once.
SETTINGS = Path(ROOT) / SETTINGS_REL

REFUSED = 'strategist-edit-guard: the architecture-strategist may not {tool} a file under {dir}/. Code goes to a coder (.claude/agents/architecture-strategist.md, "Role boundaries").'
NOT_LISTED = 'strategist-edit-guard: the architecture-strategist may not {tool} this file. Inside the repository it may edit only the documents listed in this guard and the files and folders strategist_documents names in .ai-context/project.json; code goes to a coder (.claude/agents/architecture-strategist.md, "Role boundaries").'
SETTINGS_REFUSED = 'strategist-edit-guard: the architecture-strategist may not {tool} .ai-context/project.json. It lists the project\'s documents this guard allows, so changing it is the owner\'s (.ai-context/README.md, "The protected surface").'
UNREADABLE = "strategist-edit-guard: refused {tool} by the architecture-strategist: tool_input.{field} is not an absolute path ({found}). The guard lets the architecture-strategist write only where it can place the target inside or outside the repository."
SETTINGS_FAILED = "strategist-edit-guard: refused {tool} by the architecture-strategist: the project settings could not be loaded ({error}). The guard refuses every architecture-strategist edit inside the repository until .ai-context/project.json loads, and fixing it is the owner's."


def load_reader():
    # By file path: a bare import fails in the hook's form, where the guard's own folder is
    # first on sys.path. A plain load, no sys.modules entry (the reader's docstring says why).
    spec = importlib.util.spec_from_file_location("strategist_edit_guard_project_settings", READER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _form(root: str):
    return posixpath if root.startswith("/") else ntpath


def _is_absolute(value: str, root: str) -> bool:
    if _form(root) is posixpath:
        return value.startswith("/")
    drive, rest = ntpath.splitdrive(value)
    return bool(drive) and rest[:1] in ("\\", "/")


def _key(path: str, root: str) -> str:
    key = _form(root).normpath(path)
    # POSIX leaves exactly two leading slashes to the implementation, so normpath keeps them;
    # Linux and macOS open "//x" as "/x". ntpath.normpath writes backslashes, so it never
    # returns a leading "//" and Windows is unchanged.
    if key.startswith("//"):
        key = key[1:]
    # NTFS ignores case and macOS usually does, so the whole path is folded in both forms.
    return key.casefold()


def _under(path: str, root: str, d: str) -> bool:
    module = _form(root)
    return _key(path, root).startswith(_key(module.join(root, d), root) + module.sep)


def _inside(path: str, root: str) -> bool:
    module = _form(root)
    r = _key(root, root)
    # The trailing separator is removed so a root that is a drive root or "/" still contains
    # its files; joined back, the prefix then needs one separator, so a sibling folder whose
    # name merely begins with the root's name is outside.
    k = _key(path, root)
    return k == r or k.startswith(r.rstrip(module.sep) + module.sep)


def _is(path: str, root: str, rel: str) -> bool:
    return _key(path, root) == _key(_form(root).join(root, rel), root)


def _listed(path: str, root: str, entry: str) -> bool:
    # A folder by trailing slash alone; a file by equality. Nothing is stripped or reshaped, so
    # an entry means exactly what it says.
    if entry.endswith("/"):
        return _under(path, root, entry[:-1])
    return _is(path, root, entry)


def decide(raw: bytes, root: str, settings: Path) -> tuple[int, str]:
    try:
        payload = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        return (0, "")
    if not isinstance(payload, dict):
        return (0, "")
    if payload.get("agent_type") != STRATEGIST:
        return (0, "")
    tool = payload.get("tool_name")
    field = PATH_FIELDS.get(tool)
    if field is None:
        return (0, "")
    tool_input = payload.get("tool_input")
    value = tool_input.get(field) if isinstance(tool_input, dict) else None
    found = None
    if value is None:
        found = "missing"
    elif not isinstance(value, str):
        found = "not a string"
    elif not _is_absolute(value, root):
        found = "relative"
    if found is not None:
        return (2, UNREADABLE.format(tool=tool, field=field, found=found))
    if not _inside(value, root):
        return (0, "")
    if _is(value, root, SETTINGS_REL):
        return (2, SETTINGS_REFUSED.format(tool=tool))
    if _under(value, root, TOOLS_DIR):
        return (2, REFUSED.format(tool=tool, dir=TOOLS_DIR))
    try:
        documents = load_reader().load(settings).strategist_documents
    except Exception as exc:
        return (2, SETTINGS_FAILED.format(tool=tool, error=f"{type(exc).__name__}: {exc}"))
    for entry in GENERIC_DOCUMENTS:
        if _listed(value, root, entry):
            return (0, "")
    for entry in documents:
        if _listed(value, root, entry):
            return (0, "")
    if _under(value, root, TASKS_DIR) and _key(value, root).endswith(".md"):
        return (0, "")
    if _under(value, root, TASKS_DIR) and _form(root).basename(_key(value, root)) == SESSION_LOG:
        return (0, "")
    return (2, NOT_LISTED.format(tool=tool))


def main(raw: bytes | None = None) -> int:
    if raw is None:
        raw = sys.stdin.buffer.read()
    code, message = decide(raw, ROOT, SETTINGS)
    if message:
        sys.stderr.write(message + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
