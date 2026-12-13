"""The template's own tool: it records what the template owns.

Run from a template checkout (never from a project that installed the template):

    python .ai-context/tools/template/template.py manifest
    python .ai-context/tools/template/template.py install <target>
    python .ai-context/tools/template/template.py update <target> [--approve <path>]...
    python .ai-context/tools/template/template.py uninstall <target> [--apply]

`manifest` walks the checkout, sorts every file into exactly one class and writes
`.ai-context/manifest.json`: a version and, for each managed file, its sha256 and whether update
must stop for the owner's approval before replacing it. Install and update read that record and
the class lists below.

`install` copies the template into a project once. Every refusal is decided in memory before the
first byte is written, exits 1 and leaves the target as it was: the target is the template or a
copy of it, already holds the marker, holds an install record but no marker (a failed install:
repair it with update), is not the top of a git work tree or has uncommitted changes or untracked
files (so the install can be reverted with git), the template's manifest is stale, the template's
settings hold a key with no merge rule, a project settings file does not load, the target's
settings cannot be merged or conflict with the template's, a managed path already exists with
different content, or a file or a broken link stands where a folder must go. It then writes the
managed files the target lacks, the seeds it lacks, the merged settings and ignore file, and the
record (the template's manifest plus `added`, below), runs four checks (files, settings, project
settings, interpreter) and only if all pass writes the marker `.ai-context/installed`, last. A
failed check exits 3 with no marker; the record is already there, so a second install refuses. When
it writes the list seed (`.ai-context/tools/APPROVED.md`, only where the target has none) it writes
it with the project's interpreter in place of the template's, and appends the template's
`permissions.allow` rules, with the same replacement, to the target's `allow` where missing: that
is the grant of the rows the list ships. A project with its own list gets neither. It
never runs a git write and never runs the suite.

Run from a terminal (stdin and stdout both terminals), install checks the interpreter before it
writes. If the project has no `.ai-context/project.json` of its own and the seed's interpreter is
neither a file in the target nor a command on the path, it lists the virtual environments at the
top of the target, asks which interpreter to use, shows the change and goes on only on a yes; it
then writes the seed `project.json` naming that interpreter. An empty answer, the end of input, a
backslash, an interpreter not found or any answer but yes refuses with exit 1 and nothing written.
A project's own `project.json` naming a missing interpreter is refused the same way, without a
question: install never changes it. Run any other way, nothing is asked and the interpreter is
checked after writing, as above. Limits of the step: only top-level virtual environments are
listed; a pseudo-terminal whose input never closes would wait for an answer; the answer's shape
is checked only for being empty and for a backslash.

The record's `added` section says what install put into the project's own files, so that
uninstall takes back only that: `seeds` (each seed copied, with its checksum), `settings` (`whole`
when install wrote the file because the project had none; `agent`; the `env` keys, the deny
entries and the allow rules it appended, `allow_whole` (true when install created the allow list)
and the hook groups it appended), `gitignore` (`whole`, and the lines appended) and `held`
(each managed path the project already held with the template's checksum, which install therefore
did not write). The template's own manifest never has it. Update adds to it and never removes from
it, except a hook group it replaced (below): it also adds a path it newly manages that the project
already held. A record written before the grant has neither `allow` nor `allow_whole` and reads as
granting nothing.

`update` brings a project that installed the template up to this copy of it, and finishes an
install that failed partway. It decides every file before it writes any, so a stop leaves the
target as it was. Each managed file is compared with the template's new checksum and with the
checksum the target's record holds: one already the same is left alone, one missing is written,
one that still matches its record is replaced, and any other is a local edit that stops the run
and is named. A protected file (an agent definition, the edit guard, a test) is written, created
or replaced, only when update is re-run with `--approve <path>` for it, named exactly as update
prints it; until then update prints the exact diff and stops. An approval names a path, not
content, and one that matches no protected write update would make stops the run. Every stop of
a run is printed, and nothing is written. It also refuses a missing target folder, a template
checkout, a marker with no record, a record it cannot read, a stale template manifest, and a
target whose version is newer than the template's. Writes go in this order, each only when its
bytes would change something: the managed files, the merged settings, the ignore file, the
record (the template's manifest plus `added`, the old `added` with this run's additions), and
last, after the same four checks install runs, the marker. A failed check exits 3 with no marker;
a re-run finishes an interrupted update. Seeds, `.ai-context/project.json` and
`permissions.allow` are never written. It deletes one kind of thing only: a hook group that install
or update added and the project has not changed, when the template's hooks for that event and
matcher are no longer all in the project's settings, as after the project changes its interpreter;
the template's group then replaces it, at the end of that event's list, and the record drops the
old one. Nothing else is deleted: a path the template no longer manages is listed and left in
place, and so is any other recorded settings entry the template dropped, which is named (`no
longer in the template, not removed`).

Limits of update. It cannot tell a folder that never installed the template from a failed install
with no record, so it needs no git work tree and does not check one. A hook group the project
edited is left, and the new one is added beside it, as before. A project already doubled by an
earlier update is not healed: the merge then adds nothing, so nothing is replaced. A repair never
writes a seed:
a failed install that lacks one is finished by reverting it with git and installing again, and an
install that failed before its record leaves no `added`, so uninstall later leaves what that
install added. Settings are re-serialised with a two-space indent whenever update adds an entry
to them.

`uninstall` takes the template out of a project and nothing else. It reads only the target (any
template version can uninstall any target whose record it can read) and refuses, before any write,
a template checkout, a target with no install record, one that is not the top of a clean git work
tree (so the uninstall can be reverted with git), a record it cannot read (a record with no `added`
included), settings that do not load or cannot be merged, and an ignore file that is not UTF-8.
Without `--apply` it prints what it would remove and what it would leave, and writes nothing; with
`--apply` it does exactly that, and never a git write. A managed path on the record's `held` list is
left and listed, whatever it holds now. A managed file or a seed goes only while its checksum still
matches the record; a settings entry only while it holds the value the record says install wrote
(`agent` and each `env` key by value, each deny entry, each hook group as a whole); an ignore line
by its text, the first line that matches. A container its removals emptied is pruned from the
settings (a granted allow rule goes while the list holds it, and an allow list install created
goes once that empties it); a settings file or ignore file install
wrote whole is deleted once nothing install did not write is left in it. The marker, then the
record, are the last files removed, and then each folder uninstall emptied, deepest first. What
cannot go is listed with its reason: an edited file, an edited entry, a folder that holds
something else, and a path an ignore line used to cover (`tasks/`, which holds the session log).
An uninstall that stopped partway leaves the work tree unclean, so commit the partial result (or
revert it with git) and run `uninstall --apply` again: every item already gone is skipped.

Limits of uninstall. A settings file laid out other than as `json.dumps(indent=2)` comes back with
the same entries in the two-space layout, and a project's own empty `env`, `deny` or hook list that
install filled is removed with its entries. An ignore file that lacked a final newline keeps the one
install added. A duplicated ignore pattern loses its first line. A file a later template dropped
is no longer in the record and is left behind, unlisted. An uninstall stopped after the record
was removed leaves empty folders, which git does not track. A record written before `held`
existed cannot be read: revert that install with git and install again. A held file that a later
update replaced is still left, holding the template's newer content.

The classes (the milestone plan's file classes):

- managed: install copies it and update replaces it. Every file not in another class. These, and
  only these, are in the manifest.
- seed: install copies it only where the target has none; update never writes it.
  The open-work, session-record and ideas-log seeds are installed from empty forms beside this
  script, not from the template's own files.
- merged: install and update merge it into the target's own (settings and ignore file).
- not shipped: belongs to the template repository and never reaches a project.
- the record: the manifest itself, which cannot hold its own checksum.

The checksum is sha256 over the file's bytes with every CRLF turned into LF, so a Windows checkout
and any other checkout of one commit give one answer. Known limit: two files that differ only in
line endings are the same file to the manifest, and so is a binary file that differs only where it
holds a CRLF against an LF.

The walk reads the working tree, minus `.git` and what the template's own `.gitignore` lists, read
from the file and not from git. It does not ask git for the tracked list: inside an exported copy
of the template that sits under another repository, git answers from the outer one and returns
nothing without an error (measured: 0 files, exit 0), and outside any repository it fails. It reads
three forms of line: a folder name at any depth (`tasks/`, never a file of that name), a name at
any depth, file or folder (`Thumbs.db`), and a path from the root (`.claude/settings.local.json`),
which covers that path and what is under it. Any other line (a negation, a wildcard, a leading
`/`, a backslash) is refused by naming it. A missing `.gitignore`, one with no pattern, and a
`.gitignore` below the root are refused too. It does not read `.git/info/exclude` or a user's
global excludes, so the manifest is the same on every host. Its limit: for the forms it reads it
follows git's rules as stated here, and no test compares it with git. A file in the tree that git
does not track is listed as managed, and the manifest test then fails in the next fresh checkout.

Standard library only.
"""
import argparse
import copy
import difflib
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path, PurePath, PurePosixPath

ROOT = Path(__file__).resolve().parents[3]

VERSION = "0.2.0"
RECORD = ".ai-context/manifest.json"
GIT = "git"
MARKER = ".ai-context/installed"
PROJECT = ".ai-context/project.json"
SETTINGS = ".claude/settings.json"
APPROVED = ".ai-context/tools/APPROVED.md"
GITIGNORE = ".gitignore"

# Install copies a seed only where the target has none; update never writes one.
SEEDS = (
    "CLAUDE.md",
    ".ai-context/project.json",
    ".ai-context/SESSION.md",
    ".ai-context/principles/rules.md",
    ".ai-context/principles/log.md",
    ".ai-context/open-work.md",
    ".ai-context/ideas/log.md",
    ".ai-context/tools/APPROVED.md",
    "pytest.ini",
)
MERGED = (".claude/settings.json", ".gitignore")
NOT_SHIPPED_PATHS = ("README.md", "LICENSE")
NOT_SHIPPED_FOLDER = ".ai-context/tools/template"
TEMPLATE_SCRIPT = NOT_SHIPPED_FOLDER + "/template.py"
OPEN_WORK = ".ai-context/open-work.md"
SESSION = ".ai-context/SESSION.md"
IDEAS_LOG = ".ai-context/ideas/log.md"
# The template's own open-work list, session record and ideas log hold this repository's rows,
# state and ideas, so install reads those seeds from empty forms kept beside this script.
SEED_SOURCES = {
    OPEN_WORK: NOT_SHIPPED_FOLDER + "/open-work-seed.md",
    SESSION: NOT_SHIPPED_FOLDER + "/session-seed.md",
    IDEAS_LOG: NOT_SHIPPED_FOLDER + "/ideas-log-seed.md",
}
READER = ".ai-context/tools/project-settings/project_settings.py"
# A template-only test is named so, to be covered without a list to edit.
NOT_SHIPPED_TEST_PREFIX = "tests/test_template_"

def ignore_rules(root):
    """What the root's `.gitignore` tells the walk to skip, as three sets: folder names at any
    depth (`tasks/`), names at any depth, file or folder (`Thumbs.db`), and paths from the root
    (`.claude/settings.local.json`). A line it cannot read stops it, naming the line."""
    path = Path(root) / GITIGNORE
    if not path.is_file():
        raise ValueError(f"{path} is missing: the walk takes what to skip from it")
    folders, names, paths = set(), set(), set()
    for line in path.read_bytes().decode("utf-8").split("\n"):
        pattern = line.strip()
        if not pattern or pattern.startswith("#"):
            continue
        if any(c in pattern for c in "!*?[\\") or pattern.startswith("/"):
            raise ValueError(f"{path}: the walk cannot read the line {pattern!r}")
        body = pattern.rstrip("/")
        if "/" in body:
            paths.add(body)
        elif pattern.endswith("/"):
            folders.add(body)
        else:
            names.add(body)
    if not (folders or names or paths):
        raise ValueError(f"{path} lists no pattern")
    return folders, names, paths


def walk(root):
    """Every file under `root` as a sorted POSIX relative path, minus `.git` and what the root's
    `.gitignore` lists."""
    root = Path(root)
    folders, names, paths = ignore_rules(root)
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        base = Path(dirpath)
        kept = []
        for d in dirnames:
            rel = (base / d).relative_to(root).as_posix()
            if d == ".git" or d in folders or d in names or rel in paths:
                continue
            kept.append(d)
        dirnames[:] = kept
        for name in filenames:
            if name == ".git" or name in names:
                continue
            rel = (base / name).relative_to(root).as_posix()
            if rel in paths:
                continue
            if name == GITIGNORE and base != root:
                raise ValueError(f"{rel}: the walk reads only the root's {GITIGNORE}")
            found.append(rel)
    return sorted(found)


def classes_of(rel):
    """The non-managed classes whose rule matches `rel`."""
    parts = PurePosixPath(rel).parts
    classes = []
    if rel in SEEDS:
        classes.append("seed")
    if rel in MERGED:
        classes.append("merged")
    if (
        rel in NOT_SHIPPED_PATHS
        or parts[:3] == tuple(NOT_SHIPPED_FOLDER.split("/")) and len(parts) > 3
        or rel.startswith(NOT_SHIPPED_TEST_PREFIX)
    ):
        classes.append("not shipped")
    if rel == RECORD:
        classes.append("record")
    return classes


def classify(rel):
    classes = classes_of(rel)
    if not classes:
        return "managed"
    if len(classes) > 1:
        raise ValueError(f"{rel} is in more than one class: {', '.join(classes)}")
    return classes[0]


def is_protected(rel):
    """Update stops for the owner's approval before replacing a protected file.

    Compared by path parts, at any depth, so `testsuite/` is not `tests/` and a `tests` folder
    under `docs/` is not the root's."""
    path = PurePosixPath(rel)
    parts = path.parts
    if parts[:2] == (".claude", "agents") and len(parts) > 2 and path.suffix == ".md":
        return True
    if parts[:3] == (".ai-context", "tools", "strategist-edit-guard") and len(parts) > 3:
        return True
    if parts[0] == "tests" and len(parts) > 1:
        return True
    return False


def _bytes_sha256(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def file_sha256(path):
    return _bytes_sha256(Path(path).read_bytes())


def build_manifest(root):
    root = Path(root)
    files = {}
    for rel in walk(root):
        if classify(rel) != "managed":
            continue
        files[rel] = {"sha256": file_sha256(root / rel), "protected": is_protected(rel)}
    return {"version": VERSION, "files": files}


# ---- install ----------------------------------------------------------------

# The settings keys the merge has a rule for. A template key outside them would be dropped
# silently from every project, so install refuses instead.
MERGE_KEYS = ("agent", "env", "hooks", "permissions")
MERGE_PERMISSION_KEYS = ("allow", "deny")


def _reader(root):
    """The project-settings reader, loaded by file path from the template (never imported: the
    template's tools folder is not on `sys.path`)."""
    spec = importlib.util.spec_from_file_location("template_project_settings", Path(root) / READER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def substitute_interpreter(template_obj, template_interpreter, target_interpreter):
    """A copy of the template's settings with its interpreter text replaced in every hook command.
    The template's own file is never written."""
    obj = copy.deepcopy(template_obj)
    hooks = obj.get("hooks", {})
    for groups in hooks.values():
        for group in groups:
            for hook in group.get("hooks", []):
                if "command" in hook:
                    hook["command"] = hook["command"].replace(
                        template_interpreter, target_interpreter
                    )
    return obj


def settings_shape_problems(obj):
    """Why a target's settings object cannot be merged, one message per cause (empty if it can)."""
    problems = []
    if "agent" in obj and not isinstance(obj["agent"], str):
        problems.append("agent must be a string")
    for key in ("env", "hooks", "permissions"):
        if key in obj and not isinstance(obj[key], dict):
            problems.append(f"{key} must be an object")
    hooks = obj.get("hooks")
    if isinstance(hooks, dict):
        for event, groups in hooks.items():
            if not isinstance(groups, list):
                problems.append(f"hooks.{event} must be a list")
    permissions = obj.get("permissions")
    if isinstance(permissions, dict) and "deny" in permissions:
        if not isinstance(permissions["deny"], list):
            problems.append("permissions.deny must be a list")
    return problems


def _commands_present(groups, matcher):
    present = set()
    for group in groups:
        if not isinstance(group, dict) or group.get("matcher") != matcher:
            continue
        hooks = group.get("hooks")
        if not isinstance(hooks, list):
            continue
        for hook in hooks:
            if isinstance(hook, dict) and "command" in hook:
                present.add(hook["command"])
    return present


def merge_settings(target_obj, template_obj):
    """Merge the template's settings into a target's, as (merged, conflicts). Pure: neither input
    is changed. `template_obj` already has the target's interpreter in its hook commands.

    A hook command is present when a target group of the same event and the same matcher holds
    it; missing ones are added as a new group and no existing group is edited. Deny entries are
    appended where missing. A missing `env` key or `agent` is added; a different value is a
    conflict, named by key. `allow` is never read, written or created."""
    if target_obj is None:
        return copy.deepcopy(template_obj), []
    merged = copy.deepcopy(target_obj)
    conflicts = []

    if "agent" in template_obj:
        if "agent" not in merged:
            merged["agent"] = template_obj["agent"]
        elif merged["agent"] != template_obj["agent"]:
            conflicts.append("agent")

    for key, value in template_obj.get("env", {}).items():
        env = merged.setdefault("env", {})
        if key not in env:
            env[key] = value
        elif env[key] != value:
            conflicts.append(f"env.{key}")

    for event, groups in template_obj.get("hooks", {}).items():
        for group in groups:
            existing = merged.setdefault("hooks", {}).setdefault(event, [])
            present = _commands_present(existing, group["matcher"])
            missing = [h for h in group["hooks"] if h["command"] not in present]
            if missing:
                existing.append({"matcher": group["matcher"], "hooks": copy.deepcopy(missing)})

    for entry in template_obj.get("permissions", {}).get("deny", []):
        deny = merged.setdefault("permissions", {}).setdefault("deny", [])
        if entry not in deny:
            deny.append(entry)

    return merged, conflicts


def merge_gitignore(target_text, template_text):
    """The target's ignore file with the template's missing patterns appended, or None when none
    is missing. Comment and blank lines in the template are not patterns and never merge. Lines
    are compared stripped, so a CRLF line counts as present; no line is removed or edited."""
    have = {line.strip() for line in target_text.split("\n")}
    missing = []
    for line in template_text.split("\n"):
        pattern = line.strip()
        if not pattern or pattern.startswith("#"):
            continue
        if pattern in have or pattern in missing:
            continue
        missing.append(pattern)
    if not missing:
        return None
    text = target_text
    if text and not text.endswith("\n"):
        text += "\n"
    return text + "".join(pattern + "\n" for pattern in missing)


def _write_file(target, rel, data):
    """The one write path of install: creates parent folders, writes bytes."""
    path = Path(target) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _git(target, *args):
    # `--no-optional-locks`: a status must not refresh the index, or "nothing written" would be
    # untrue of the target's own `.git`. No `cwd=`: a missing folder must not raise. Git prints
    # paths as UTF-8; decoding them with the locale code page would make a target folder with a
    # non-ASCII name compare unequal to its own top folder and be refused falsely.
    return subprocess.run(
        [GIT, "-C", str(target), "--no-optional-locks", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _same_folder(a, b):
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def _git_problems(target, action="install"):
    try:
        top = _git(target, "rev-parse", "--show-toplevel")
    except OSError as error:
        return [f"git could not be run: {error}"]
    if top.returncode != 0:
        return [f"{target} is not a git work tree"]
    top_path = top.stdout.strip()
    if not _same_folder(top_path, target):
        return [
            f"{target} is inside the work tree at {top_path}; {action} at the work tree's top "
            "folder"
        ]
    status = _git(target, "status", "--porcelain", "--untracked-files=all")
    if status.returncode != 0:
        return [f"git status failed in {target}: {status.stderr.strip()}"]
    if status.stdout.strip():
        lines = status.stdout.splitlines()
        shown = "; ".join(line.strip() for line in lines[:5])
        more = f" (and {len(lines) - 5} more)" if len(lines) > 5 else ""
        return [
            f"{target} has uncommitted changes or untracked files, so the {action} could not be "
            f"reverted with git: {shown}{more}"
        ]
    return []


def _template_state(root):
    """What install and update both need from the template itself: (refusal messages, None, None)
    or (None, the template's manifest, the template's settings object)."""
    try:
        recorded = json.loads((root / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        recorded = None
    if recorded is None or build_manifest(root) != recorded:
        return [
            f"the template's manifest does not match its files; rebuild it with "
            f"template.py manifest in {root}"
        ], None, None

    template_settings = json.loads((root / SETTINGS).read_bytes())
    unruled = [key for key in template_settings if key not in MERGE_KEYS]
    unruled += [
        f"permissions.{key}"
        for key in template_settings.get("permissions", {})
        if key not in MERGE_PERMISSION_KEYS
    ]
    if unruled:
        return [
            f"the template's {SETTINGS} has no merge rule for {', '.join(unruled)}"
        ], None, None
    return None, recorded, template_settings


def _list_of(value):
    """`value` when it is a list, else an empty one: update never reads `allow`, so a project's
    own `allow` of another shape must not fail it."""
    return value if isinstance(value, list) else []


def _grant(merged, rules):
    """Append each rule the allow list does not hold, to `merged` in place. The list (and
    `permissions`) is created only when there is a rule to add."""
    allow = _list_of(merged.get("permissions", {}).get("allow"))
    missing = [rule for rule in dict.fromkeys(rules) if rule not in allow]
    if missing:
        merged.setdefault("permissions", {}).setdefault("allow", []).extend(missing)


def _settings_additions(before, merged):
    """What the merge added to the target's settings, as the `added.settings` shape. `before` is
    the parsed target settings, or None when the target had none (the whole file is then the
    template's). Computed from the two objects, not from the merge, because `merge_settings` only
    appends: a missing key, the deny entries past the old ones, the groups past the old ones."""
    base = before if before is not None else {}
    added = {
        "whole": before is None, "agent": None, "env": {}, "deny": [], "allow": [],
        "allow_whole": False, "hooks": {},
    }
    if "agent" in merged and "agent" not in base:
        added["agent"] = merged["agent"]
    for key, value in merged.get("env", {}).items():
        if key not in base.get("env", {}):
            added["env"][key] = value
    old_deny = len(base.get("permissions", {}).get("deny", []))
    added["deny"] = list(merged.get("permissions", {}).get("deny", [])[old_deny:])
    # The rules the grant appended: the entries past the target's old list. `allow_whole` is true
    # when the list is in the result and the target had none.
    old_allow = _list_of(base.get("permissions", {}).get("allow"))
    added["allow"] = list(_list_of(merged.get("permissions", {}).get("allow"))[len(old_allow):])
    added["allow_whole"] = (
        "allow" in merged.get("permissions", {}) and "allow" not in base.get("permissions", {})
    )
    for event, groups in merged.get("hooks", {}).items():
        new_groups = groups[len(base.get("hooks", {}).get(event, [])):]
        if new_groups:
            added["hooks"][event] = copy.deepcopy(new_groups)
    return added


def _without_replaced(parsed, merged, recorded_hooks):
    """The hook groups update replaces, as (base, replaced). Pure: no input is changed.

    `parsed` is the project's settings object, `merged` is `merge_settings(parsed, template)` and
    `recorded_hooks` is the record's `added.settings.hooks`. For each event, the appended matchers
    are those of the groups `merged` holds past the length of `parsed`'s list. A group of that
    event is replaced, and left out of `base`, when its matcher is one of them and it equals
    (`==`) a group the record holds for that event: install or update added it, and the project
    has not changed it. Every other group stays in `base`, in its order."""
    base = copy.deepcopy(parsed)
    replaced = {}
    for event, groups in merged.get("hooks", {}).items():
        if event not in base.get("hooks", {}):
            continue
        appended = {
            group.get("matcher")
            for group in groups[len(parsed["hooks"][event]):]
            if isinstance(group, dict)
        }
        recorded = recorded_hooks.get(event, [])
        kept = []
        for group in base["hooks"][event]:
            if isinstance(group, dict) and group.get("matcher") in appended and group in recorded:
                replaced.setdefault(event, []).append(group)
            else:
                kept.append(group)
        base["hooks"][event] = kept
    return base, replaced


def _settings_plan(
    root, target, template_settings, interpreter=None, recorded_hooks=None, grant=False
):
    """The settings merge both commands run: (refusal messages, None) or (None, (the bytes to
    write or None when the target's settings already hold everything, the template's settings
    with the target's interpreter, that interpreter, what the merge adds as `added.settings`, the
    hook groups the merge replaces, by event)). `interpreter`, when given, is used in place of the
    one read from the target. `recorded_hooks`, when given, lets the merge replace a group install
    or update added and the project has not changed (`_without_replaced`). `grant`, install's alone
    and only when it writes the list seed, appends the template's allow rules, with the target's
    interpreter, to the target's `allow` after the merge, which never reads `allow` itself."""
    reader = _reader(root)
    try:
        template_interpreter = reader.load(root / PROJECT).interpreter
        if interpreter is not None:
            target_interpreter = interpreter
        elif (target / PROJECT).exists():
            target_interpreter = reader.load(target / PROJECT).interpreter
        else:
            target_interpreter = template_interpreter
    except reader.ProjectSettingsError as error:
        return [str(error)], None

    substituted = substitute_interpreter(
        template_settings, template_interpreter, target_interpreter
    )

    rules = []
    if grant:
        rules = [
            rule.replace(template_interpreter, target_interpreter)
            for rule in template_settings.get("permissions", {}).get("allow", [])
        ]

    settings_bytes = None
    target_settings_path = target / SETTINGS
    if target_settings_path.exists():
        try:
            parsed = json.loads(target_settings_path.read_bytes())
        except ValueError:
            parsed = None
        if not isinstance(parsed, dict):
            return [f"{target_settings_path} is not a JSON object"], None
        shape = settings_shape_problems(parsed)
        if shape:
            return [f"{target_settings_path}: {problem}" for problem in shape], None
        merged, conflicts = merge_settings(parsed, substituted)
        if conflicts:
            return [
                f"settings conflict: {name} differs from the template's in "
                f"{target_settings_path}; resolve it by hand and re-run"
                for name in conflicts
            ], None
        before = parsed
        replaced = {}
        if recorded_hooks is not None:
            base, replaced = _without_replaced(parsed, merged, recorded_hooks)
            if replaced:
                merged, _ = merge_settings(base, substituted)
                before = base
        if rules and not isinstance(parsed.get("permissions", {}).get("allow", []), list):
            return [f"{target_settings_path}: permissions.allow must be a list"], None
        _grant(merged, rules)
        if merged != parsed:
            settings_bytes = (json.dumps(merged, indent=2) + "\n").encode("utf-8")
    else:
        merged, _ = merge_settings(None, substituted)
        # A file written whole starts with an empty allow list, never the template's rules:
        # only the grant puts rules in it, and update does not grant.
        if "allow" in merged.get("permissions", {}):
            merged["permissions"]["allow"] = []
        _grant(merged, rules)
        settings_bytes = (json.dumps(merged, indent=2) + "\n").encode("utf-8")
        before = None
        replaced = {}
    return None, (
        settings_bytes,
        substituted,
        target_interpreter,
        _settings_additions(before, merged),
        replaced,
    )


def _gitignore_plan(root, target):
    """The target's ignore file with the template's missing lines appended: (the bytes to write or
    None when none is missing, what that adds as `added.gitignore`)."""
    ignore_path = target / GITIGNORE
    exists = ignore_path.exists()
    current = ignore_path.read_bytes().decode("utf-8") if exists else ""
    template_ignore = (root / GITIGNORE).read_bytes().decode("utf-8")
    merged_ignore = merge_gitignore(current, template_ignore)
    if merged_ignore is None:
        return None, {"whole": False, "lines": []}
    # The merge only appends, one pattern per line (after a newline it may have added).
    lines = [line for line in merged_ignore[len(current):].split("\n") if line]
    return merged_ignore.encode("utf-8"), {"whole": not exists, "lines": lines}


def _blocking_ancestor(target, rel):
    """The outermost ancestor of `rel` (the target's root excluded) that is present and not a
    folder, or None. `lexists`, so a link whose folder is gone counts as present: `mkdir` under
    one raises, which is what a write must not run into after earlier writes."""
    for ancestor in reversed(PurePosixPath(rel).parents[:-1]):
        path = target / ancestor
        if os.path.lexists(path) and not path.is_dir():
            return ancestor
    return None


def _record_bytes(manifest, added):
    """The target's record: the template's manifest plus `added`, in the `manifest` layout, so a
    run with nothing to change writes the same bytes again."""
    record = {**manifest, "added": added}
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _prepare(root, target, interpreter=None):
    """Every decision install makes before it writes: (refusal messages, None) or (None, plan).
    `interpreter`, when given, is the one the user chose in the terminal step: the seed
    `project.json` is written naming it."""
    if (target / TEMPLATE_SCRIPT).exists():
        return [f"{target} is a template checkout (it holds {TEMPLATE_SCRIPT})"], None
    if (target / MARKER).exists():
        return [f"{target} is already installed (it holds {MARKER})"], None
    if (target / RECORD).exists():
        return [
            f"{target} holds an install record but no marker; repair it with update"
        ], None

    problems = _git_problems(target)
    if problems:
        return problems, None

    refusals, recorded, template_settings = _template_state(root)
    if refusals:
        return refusals, None

    # The rows come with the list seed, so the grant applies exactly when install writes it.
    grant = not (target / APPROVED).exists()
    refusals, settings_plan = _settings_plan(
        root, target, template_settings, interpreter=interpreter, grant=grant
    )
    if refusals:
        return refusals, None
    settings_bytes, substituted, target_interpreter, settings_added, _ = settings_plan

    writes = []
    collisions = []
    held = []
    for rel, entry in recorded["files"].items():
        dest = target / rel
        if not dest.exists():
            writes.append((rel, (root / rel).read_bytes()))
        elif not dest.is_file() or file_sha256(dest) != entry["sha256"]:
            collisions.append(rel)
        else:
            # The project's own already (its checksum matches, line endings aside): install does
            # not write it, so uninstall must not take it.
            held.append(rel)
    if collisions:
        return [
            f"{target}: already exists with different content: {', '.join(sorted(collisions))}"
        ], None
    managed_count = len(writes)

    seeds_added = {}
    for rel in SEEDS:
        if not (target / rel).exists():
            data = (root / SEED_SOURCES.get(rel, rel)).read_bytes()
            if rel == PROJECT and interpreter is not None:
                seed = json.loads(data)
                data = (json.dumps({**seed, "interpreter": interpreter}, indent=2) + "\n").encode(
                    "utf-8"
                )
            if rel == APPROVED:
                template_interpreter = _reader(root).load(root / PROJECT).interpreter
                data = data.replace(
                    template_interpreter.encode("utf-8"), target_interpreter.encode("utf-8")
                )
            writes.append((rel, data))
            seeds_added[rel] = _bytes_sha256(data)
    seed_count = len(writes) - managed_count

    if settings_bytes is not None:
        writes.append((SETTINGS, settings_bytes))

    ignore_bytes, ignore_added = _gitignore_plan(root, target)
    if ignore_bytes is not None:
        writes.append((GITIGNORE, ignore_bytes))

    added = {
        "seeds": seeds_added,
        "settings": settings_added,
        "gitignore": ignore_added,
        "held": sorted(held),
    }
    writes.append((RECORD, _record_bytes(recorded, added)))

    # Every path install will write, the marker included, is checked before the first write: a
    # file where a folder belongs would make `_write_file`'s mkdir raise after earlier writes.
    blocked = []
    for rel in [rel for rel, _ in writes] + [MARKER]:
        blocker = _blocking_ancestor(target, rel)
        if blocker is not None:
            blocked.append((rel, blocker))
    if blocked:
        return [
            f"{target}: {blocker.as_posix()} is not a folder, so {rel} cannot be written"
            for rel, blocker in sorted(blocked)
        ], None
    return None, {
        "writes": writes,
        "managed": managed_count,
        "seeds": seed_count,
        "recorded": recorded,
        "substituted": substituted,
        "interpreter": target_interpreter,
    }


def _check_files(root, target, recorded):
    problems = []
    for rel, entry in recorded["files"].items():
        path = Path(target) / rel
        if not path.is_file():
            problems.append(f"{rel} is missing from the target")
        elif file_sha256(path) != entry["sha256"]:
            problems.append(f"{rel} does not match the template's checksum")
    return problems


def _check_settings(root, target, substituted):
    path = Path(target) / SETTINGS
    try:
        obj = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return [f"{SETTINGS} cannot be read as JSON"]
    if not isinstance(obj, dict):
        return [f"{SETTINGS} is not a JSON object"]
    shape = settings_shape_problems(obj)
    if shape:
        return [f"{SETTINGS}: {problem}" for problem in shape]
    merged, conflicts = merge_settings(obj, substituted)
    if conflicts:
        return [f"{SETTINGS} conflicts with the template at {', '.join(conflicts)}"]
    if merged != obj:
        return [f"{SETTINGS} lacks entries the template requires"]
    return []


def _check_project(root, target):
    reader = _reader(root)
    try:
        reader.load(Path(target) / PROJECT)
    except reader.ProjectSettingsError as error:
        return [str(error)]
    return []


def _check_interpreter(root, target, interpreter):
    """The first word of the interpreter is a file (relative to the target, or absolute) or, when
    it holds no separator, a command on the path. A relative word never goes to `which`, which
    would resolve it against the current directory instead of the target."""
    word = interpreter.split()[0]
    if (Path(target) / word).is_file():
        return []
    if "/" not in word and "\\" not in word and shutil.which(word):
        return []
    return [f"the interpreter {word!r} is neither a file in the target nor a command on the path"]


STOP_MESSAGE = (
    "no interpreter chosen, so nothing was written; choose one when install asks, or name it in "
    ".ai-context/project.json and commit that file before installing"
)


def _terminal_ask():
    """`input` when both streams are terminals, else None. Both: on Windows `NUL` reports a
    terminal, and an agent's shell has a terminal-like stdin with a piped stdout."""
    if sys.stdin.isatty() and sys.stdout.isatty():
        return input
    return None


def _venv_candidates(target):
    """The interpreters of the virtual environments at the top of `target`, as the start-up
    inventory finds them: a folder holding `pyvenv.cfg`, its `Scripts/python.exe` then its
    `bin/python`, each only if it is a file. Top level only, folders in sorted order."""
    found = []
    for folder in sorted(path for path in Path(target).iterdir() if path.is_dir()):
        if not (folder / "pyvenv.cfg").is_file():
            continue
        for tail in ("Scripts/python.exe", "bin/python"):
            if (folder / tail).is_file():
                found.append(f"{folder.name}/{tail}")
    return found


def _choose_interpreter(root, target, plan, ask):
    """The terminal step: (refusal messages, None) or (None, the interpreter the user chose).
    Nothing is written. The project's own `project.json` is never changed, so a bad interpreter in
    it is refused with the edit to make, without a question."""
    seed = plan["interpreter"]
    if (target / PROJECT).exists():
        word = seed.split()[0]
        return [
            f"the interpreter {word!r} named in {PROJECT} is neither a file in the target nor a "
            f"command on the path; install does not change that file: set its \"interpreter\", "
            "commit it, and run install again"
        ], None

    print(
        f"The hooks need a Python interpreter. The seed names {seed!s}, which is neither a file "
        f"in {target} nor a command on the path."
    )
    candidates = _venv_candidates(target)
    if candidates:
        print(f"Virtual environments found in {target}:")
        for candidate in candidates:
            print(f"  {candidate}")
    else:
        print(f"No virtual environment was found at the top of {target}.")

    try:
        answer = ask(
            "Interpreter for the hooks (a path in the project, an absolute path, or a command on "
            "the path; Enter to stop): "
        ).strip()
    except EOFError:
        answer = ""
    if not answer:
        return [STOP_MESSAGE], None
    if "\\" in answer:
        return [f"the interpreter {answer!r} holds a backslash; write it with forward slashes"], None
    problems = _check_interpreter(root, target, answer)
    if problems:
        return problems, None

    template_settings = json.loads((root / SETTINGS).read_bytes())
    chosen = substitute_interpreter(template_settings, seed, answer)
    print(
        f'Install will write {PROJECT} with "interpreter": {json.dumps(answer)}, and the hooks '
        "will run:"
    )
    for event, groups in template_settings.get("hooks", {}).items():
        for group, new_group in zip(groups, chosen["hooks"][event]):
            for hook, new_hook in zip(group.get("hooks", []), new_group.get("hooks", [])):
                if new_hook.get("command") != hook.get("command"):
                    print(f"  {new_hook['command']}")

    try:
        confirmed = ask("Install with this interpreter? [y/N]: ").strip().lower()
    except EOFError:
        confirmed = ""
    if confirmed not in ("y", "yes"):
        return [STOP_MESSAGE], None
    return None, answer


def install(root, target, ask=None):
    root, target = Path(root), Path(target)
    refusals, plan = _prepare(root, target)
    if refusals:
        for message in refusals:
            print(f"install refused: {message}", file=sys.stderr)
        return 1

    if ask is not None and _check_interpreter(root, target, plan["interpreter"]):
        refusals, chosen = _choose_interpreter(root, target, plan, ask)
        if not refusals:
            refusals, plan = _prepare(root, target, interpreter=chosen)
        if refusals:
            for message in refusals:
                print(f"install refused: {message}", file=sys.stderr)
            return 1

    for rel, data in plan["writes"]:
        _write_file(target, rel, data)

    problems = []
    problems += _check_files(root, target, plan["recorded"])
    problems += _check_settings(root, target, plan["substituted"])
    problems += _check_project(root, target)
    problems += _check_interpreter(root, target, plan["interpreter"])
    if problems:
        for problem in problems:
            print(f"install check failed: {problem}", file=sys.stderr)
        print(
            f"install incomplete: no marker written; repair it with update ({target})",
            file=sys.stderr,
        )
        return 3

    _write_file(target, MARKER, (VERSION + "\n").encode("utf-8"))
    print(
        f"installed into {target}: {plan['managed']} managed files, {plan['seeds']} seeds, "
        f"{len(plan['writes']) - plan['managed'] - plan['seeds']} other files written. "
        f"Next: {plan['interpreter']} -m pytest"
    )
    return 0


# ---- update -----------------------------------------------------------------


def _version_tuple(text):
    return tuple(int(part) for part in text.split("."))


def _empty_added():
    return {
        "seeds": {},
        "settings": {
            "whole": False, "agent": None, "env": {}, "deny": [], "allow": [],
            "allow_whole": False, "hooks": {},
        },
        "gitignore": {"whole": False, "lines": []},
        "held": [],
    }


def _expect(value, kind):
    if not isinstance(value, kind):
        raise TypeError(f"expected {kind.__name__}, got {type(value).__name__}")
    return value


def _read_added(data, required):
    """The record's `added` section, every key checked; raises on any damage. A record without
    one is the empty section when `required` is False (a record written before `added` existed)
    and a KeyError when it is True."""
    if "added" not in data:
        if not required:
            return _empty_added()
        raise KeyError("added")
    raw = data["added"]
    seeds = {_expect(rel, str): _expect(sha, str) for rel, sha in raw["seeds"].items()}
    raw_settings = _expect(raw["settings"], dict)
    hooks = {}
    for event, groups in _expect(raw_settings["hooks"], dict).items():
        hooks[_expect(event, str)] = []
        for group in _expect(groups, list):
            _expect(group["matcher"], str)
            for hook in _expect(group["hooks"], list):
                _expect(hook["command"], str)
            hooks[event].append(group)
    agent = raw_settings["agent"]
    if agent is not None:
        _expect(agent, str)
    raw_ignore = _expect(raw["gitignore"], dict)
    return {
        "seeds": seeds,
        "settings": {
            "whole": _expect(raw_settings["whole"], bool),
            "agent": agent,
            "env": {_expect(k, str): v for k, v in _expect(raw_settings["env"], dict).items()},
            "deny": [_expect(entry, str) for entry in _expect(raw_settings["deny"], list)],
            # A record written before the grant has neither key: it granted nothing.
            "allow": [
                _expect(rule, str) for rule in _expect(raw_settings.get("allow", []), list)
            ],
            "allow_whole": _expect(raw_settings.get("allow_whole", False), bool),
            "hooks": hooks,
        },
        "gitignore": {
            "whole": _expect(raw_ignore["whole"], bool),
            "lines": [_expect(line, str) for line in _expect(raw_ignore["lines"], list)],
        },
        # A missing key is refused, not read as empty: an empty list would hand uninstall every
        # file the project already held.
        "held": [_expect(rel, str) for rel in _expect(raw["held"], list)],
    }


def _read_install_record(target, required_added=False):
    """The target's record as (version tuple, {rel: sha256}, its `added` section); raises on any
    damage."""
    data = json.loads((target / RECORD).read_text(encoding="utf-8"))
    version = _version_tuple(data["version"])
    files = {rel: entry["sha256"] for rel, entry in data["files"].items()}
    return version, files, _read_added(data, required_added)


def _merge_added(old, run):
    """The old `added` with this run's additions: it adds and never removes, so what an earlier
    install or update recorded is still there for uninstall. Update never writes a seed."""
    before, new = old["settings"], run["settings"]
    env = dict(before["env"])
    for key, value in new["env"].items():
        env.setdefault(key, value)
    deny = list(before["deny"])
    deny += [entry for entry in new["deny"] if entry not in deny]
    allow = list(before["allow"])
    allow += [rule for rule in new["allow"] if rule not in allow]
    hooks = {event: list(groups) for event, groups in before["hooks"].items()}
    for event, groups in new["hooks"].items():
        have = hooks.setdefault(event, [])
        have += [group for group in groups if group not in have]
    lines = list(old["gitignore"]["lines"])
    lines += [line for line in run["gitignore"]["lines"] if line not in lines]
    return {
        "seeds": dict(old["seeds"]),
        "settings": {
            "whole": before["whole"] or new["whole"],
            "agent": before["agent"] if before["agent"] is not None else new["agent"],
            "env": env,
            "deny": deny,
            "allow": allow,
            "allow_whole": before["allow_whole"] or new["allow_whole"],
            "hooks": hooks,
        },
        "gitignore": {
            "whole": old["gitignore"]["whole"] or run["gitignore"]["whole"],
            "lines": lines,
        },
        "held": sorted(set(old["held"]) | set(run["held"])),
    }


def _dropped_entries(recorded, substituted):
    """Each recorded settings entry the template (with the target's interpreter) no longer
    carries, named as update and uninstall print it. Reported, never removed."""
    dropped = []
    if recorded["agent"] is not None and "agent" not in substituted:
        dropped.append("agent")
    for key in recorded["env"]:
        if key not in substituted.get("env", {}):
            dropped.append(f"env.{key}")
    for entry in recorded["deny"]:
        if entry not in substituted.get("permissions", {}).get("deny", []):
            dropped.append(f"permissions.deny {entry}")
    for event, groups in recorded["hooks"].items():
        for group in groups:
            carried = _commands_present(
                substituted.get("hooks", {}).get(event, []), group["matcher"]
            )
            if any(hook["command"] not in carried for hook in group["hooks"]):
                dropped.append(f"hooks.{event} {group['matcher']}")
    return list(dict.fromkeys(dropped))


def _lf_text(data):
    # Line endings are normalised the way the checksum does, so a diff shows what changed.
    return data.replace(b"\r\n", b"\n").decode("utf-8")


def _diff_text(rel, current, new):
    """The unified diff of the target's current text (empty when absent) against the new text."""
    lines = []
    for line in difflib.unified_diff(
        current.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"a/{rel}",
        tofile=f"b/{rel}",
    ):
        lines.append(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
    return "".join(lines)


def _prepare_update(root, target, approvals):
    """Every decision update makes, and no write: (refusal messages, None) or (None, plan). The
    plan's `stops` are what stops the run (a local edit, a protected change not approved, an
    approval that matches nothing); a run with any writes nothing."""
    if not target.is_dir():
        return [f"{target} is not a folder"], None
    if (target / TEMPLATE_SCRIPT).exists():
        return [f"{target} is a template checkout (it holds {TEMPLATE_SCRIPT})"], None
    has_record = (target / RECORD).exists()
    if (target / MARKER).exists() and not has_record:
        return [f"{target} holds the marker but no install record"], None

    old_version, old, old_added = None, {}, _empty_added()
    if has_record:
        try:
            old_version, old, old_added = _read_install_record(target)
        except (ValueError, KeyError, TypeError, AttributeError):
            return [f"{target / RECORD} install record cannot be read"], None

    refusals, new, template_settings = _template_state(root)
    if refusals:
        return refusals, None
    if old_version is not None and old_version > _version_tuple(new["version"]):
        return [
            f"{target} is at version {'.'.join(map(str, old_version))}, which is newer than the "
            f"template's {new['version']}"
        ], None

    refusals, settings_plan = _settings_plan(
        root, target, template_settings, recorded_hooks=old_added["settings"]["hooks"]
    )
    if refusals:
        return refusals, None
    settings_bytes, substituted, interpreter, settings_added, replaced = settings_plan

    # A group the merge replaces is no longer in the project's settings, so the record drops it
    # before the new group is added: uninstall must not look for it, and it is not "dropped".
    old_added = copy.deepcopy(old_added)
    old_hooks = old_added["settings"]["hooks"]
    for event, groups in replaced.items():
        for group in groups:
            if group in old_hooks[event]:
                old_hooks[event].remove(group)
        if not old_hooks[event]:
            del old_hooks[event]

    stops = []
    diffs = []
    writes = []
    held = []
    protected_writes = set()

    def queue(rel, entry):
        if entry["protected"]:
            protected_writes.add(rel)
            if rel not in approvals:
                path = target / rel
                current = _lf_text(path.read_bytes()) if path.exists() else ""
                diffs.append(_diff_text(rel, current, _lf_text((root / rel).read_bytes())))
                stops.append(
                    f"{rel} is protected and would change; read the diff above, then re-run "
                    f"with --approve {rel}"
                )
                return
        writes.append((rel, (root / rel).read_bytes()))

    for rel in sorted(new["files"]):
        entry = new["files"][rel]
        path = target / rel
        # A file where a folder belongs would make the write's mkdir raise after earlier files
        # were written, so it is decided here, as a local edit, before any write.
        blocker = _blocking_ancestor(target, rel)
        if blocker is not None:
            stops.append(
                f"local edit: {blocker.as_posix()} is not a folder in the target, so {rel} "
                "cannot be written"
            )
            continue
        if path.exists() and not path.is_file():
            stops.append(f"local edit: {rel} is not a file in the target")
            continue
        current = file_sha256(path) if path.exists() else None
        if current == entry["sha256"]:
            # A file the project held when the template began to manage it is the project's.
            if rel not in old:
                held.append(rel)
            continue
        if current is None:
            queue(rel, entry)
        elif current == old.get(rel):
            queue(rel, entry)
        else:
            stops.append(f"local edit: {rel} differs from the template's last install")

    for rel in approvals:
        if rel not in protected_writes:
            stops.append(
                f"--approve {rel} matches no protected file update would write; give the path "
                "exactly as update prints it"
            )

    managed_count = len(writes)
    if settings_bytes is not None:
        writes.append((SETTINGS, settings_bytes))
    ignore_bytes, ignore_added = _gitignore_plan(root, target)
    if ignore_bytes is not None:
        writes.append((GITIGNORE, ignore_bytes))
    added = _merge_added(
        old_added, {"settings": settings_added, "gitignore": ignore_added, "held": held}
    )
    record_bytes = _record_bytes(new, added)
    if not has_record or (target / RECORD).read_bytes() != record_bytes:
        writes.append((RECORD, record_bytes))

    return None, {
        "stops": stops,
        "diffs": diffs,
        "writes": writes,
        "managed": managed_count,
        "new": new,
        "substituted": substituted,
        "interpreter": interpreter,
        "dropped": sorted(rel for rel in old if rel not in new["files"]),
        "dropped_entries": _dropped_entries(added["settings"], substituted),
    }


def update(root, target, approvals=()):
    root, target = Path(root), Path(target)
    refusals, plan = _prepare_update(root, target, list(approvals))
    if refusals:
        for message in refusals:
            print(f"update refused: {message}", file=sys.stderr)
        return 1
    if plan["stops"]:
        for text in plan["diffs"]:
            sys.stdout.write(text)
        for message in plan["stops"]:
            print(f"update stopped: {message}", file=sys.stderr)
        return 1

    for rel, data in plan["writes"]:
        _write_file(target, rel, data)
    for rel in plan["dropped"]:
        print(f"no longer managed, left in place: {rel}")
    for entry in plan["dropped_entries"]:
        print(f"no longer in the template, not removed: {SETTINGS} {entry}")

    new = plan["new"]
    problems = []
    problems += _check_files(root, target, new)
    problems += _check_settings(root, target, plan["substituted"])
    problems += _check_project(root, target)
    problems += _check_interpreter(root, target, plan["interpreter"])
    if problems:
        for problem in problems:
            print(f"update check failed: {problem}", file=sys.stderr)
        print(
            f"update incomplete: no marker written; fix the cause and re-run update ({target})",
            file=sys.stderr,
        )
        return 3

    marker = (new["version"] + "\n").encode("utf-8")
    if not (target / MARKER).exists() or (target / MARKER).read_bytes() != marker:
        _write_file(target, MARKER, marker)
    print(
        f"updated {target} to {new['version']}: {plan['managed']} managed files written, "
        f"{len(plan['writes']) - plan['managed']} other files written. "
        f"Next: {plan['interpreter']} -m pytest"
    )
    return 0


# ---- uninstall --------------------------------------------------------------

CHANGED = "changed since install"
HELD = "held before the template managed it"


def _remove_file(target, rel):
    """The one file-removal path of uninstall."""
    os.remove(Path(target) / rel)


def _remove_folder(target, rel):
    """The one folder-removal path of uninstall. `rmdir` refuses a folder that holds anything."""
    os.rmdir(Path(target) / rel)


def _hollow(value):
    """True for an object or list that holds nothing but hollow objects and lists, at any depth:
    the template's `"allow": []` is why a settings file install wrote whole is not `{}` once its
    entries are gone."""
    if isinstance(value, dict):
        return all(_hollow(item) for item in value.values())
    if isinstance(value, list):
        return all(_hollow(item) for item in value)
    return False


def _plan_settings(obj, recorded, lines):
    """Take out of `obj` (the project's parsed settings, changed in place) each entry the record
    says install added and the project still holds as written, and prune the containers that
    emptied. An entry that differs is left and listed. A granted allow rule goes while the list
    holds it, and an allow list install created goes once that empties it."""
    agent = recorded["agent"]
    if agent is not None and obj.get("agent") == agent:
        del obj["agent"]
        lines.append(f"remove {SETTINGS} agent")
    elif agent is not None and "agent" in obj:
        lines.append(f"leave {SETTINGS} agent: {CHANGED}")

    env = obj.get("env", {})
    env_removed = False
    for key, value in recorded["env"].items():
        if key not in env:
            continue
        if env[key] == value:
            del env[key]
            env_removed = True
            lines.append(f"remove {SETTINGS} env.{key}")
        else:
            lines.append(f"leave {SETTINGS} env.{key}: {CHANGED}")

    permissions = obj.get("permissions", {})
    deny = permissions.get("deny", [])
    deny_removed = False
    for entry in recorded["deny"]:
        if entry in deny:
            deny.remove(entry)
            deny_removed = True
            lines.append(f"remove {SETTINGS} permissions.deny {entry}")

    allow = permissions.get("allow", [])
    if isinstance(allow, list):
        for rule in recorded["allow"]:
            if rule in allow:
                allow.remove(rule)
                lines.append(f"remove {SETTINGS} permissions.allow {rule}")

    hooks = obj.get("hooks", {})
    events_removed = []
    for event, groups in recorded["hooks"].items():
        have = hooks.get(event, [])
        for group in groups:
            name = f"hooks.{event} {group['matcher']}"
            commands = {hook["command"] for hook in group["hooks"]}
            if group in have:
                have.remove(group)
                events_removed.append(event)
                lines.append(f"remove {SETTINGS} {name}")
            elif _commands_present(have, group["matcher"]) & commands:
                lines.append(f"leave {SETTINGS} {name}: {CHANGED}")

    if env_removed and not env:
        del obj["env"]
    events_pruned = False
    for event in events_removed:
        if event in hooks and hooks[event] == []:
            del hooks[event]
            events_pruned = True
    if events_pruned and not hooks:
        del obj["hooks"]
    deny_pruned = False
    if deny_removed and deny == []:
        del permissions["deny"]
        deny_pruned = True
    if recorded["allow_whole"] and permissions.get("allow") == []:
        del permissions["allow"]
    if deny_pruned and not permissions:
        del obj["permissions"]


def _plan_gitignore(text, recorded, lines):
    """The ignore file's text without the first line that matches each recorded pattern (its own
    line ending goes with it), and the patterns removed."""
    parts = text.split("\n")
    removed = []
    for pattern in recorded["lines"]:
        for index, part in enumerate(parts):
            if part.strip() == pattern:
                del parts[index]
                removed.append(pattern)
                lines.append(f"remove {GITIGNORE} {pattern}")
                break
    return "\n".join(parts), removed


def _plan_uninstall(target):
    """Every decision uninstall makes, and no write: (refusal messages, None) or (None, {the item
    lines to print, the operations to perform in order}). Without `--apply` the plan is printed;
    with it, the same plan is performed."""
    if (target / TEMPLATE_SCRIPT).exists():
        return [f"{target} is a template checkout (it holds {TEMPLATE_SCRIPT})"], None
    if not (target / RECORD).exists():
        return [f"{target} has no install record"], None
    problems = _git_problems(target, "uninstall")
    if problems:
        return problems, None
    try:
        _, files, added = _read_install_record(target, required_added=True)
        held = set(added["held"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return [f"{target / RECORD} install record cannot be read"], None
    # A path outside the project would make uninstall delete what the project does not own.
    for rel in [*files, *added["seeds"]]:
        pure = PurePath(rel)
        if pure.anchor or ".." in pure.parts:
            return [f"{target / RECORD} install record cannot be read"], None

    settings_path = target / SETTINGS
    settings = None
    if settings_path.is_file():
        try:
            settings = json.loads(settings_path.read_bytes())
        except ValueError:
            settings = None
        if not isinstance(settings, dict):
            return [f"{settings_path} is not a JSON object"], None
        shape = settings_shape_problems(settings)
        if shape:
            return [f"{settings_path}: {problem}" for problem in shape], None
    ignore_path = target / GITIGNORE
    ignore_text = None
    if ignore_path.is_file():
        try:
            ignore_text = ignore_path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            return [f"{ignore_path} is not UTF-8 text"], None

    lines = []
    ops = []
    removed_files = []

    for rel in sorted(files):
        path = target / rel
        if not os.path.lexists(path):
            continue
        if rel in held:
            lines.append(f"leave {rel}: {HELD}")
            continue
        if path.is_file() and file_sha256(path) == files[rel]:
            lines.append(f"remove {rel}")
            ops.append(("file", rel))
            removed_files.append(rel)
        else:
            lines.append(f"leave {rel}: {CHANGED}")
    for rel in sorted(added["seeds"]):
        path = target / rel
        if not os.path.lexists(path):
            continue
        if path.is_file() and file_sha256(path) == added["seeds"][rel]:
            lines.append(f"remove {rel}")
            ops.append(("file", rel))
            removed_files.append(rel)
        else:
            lines.append(f"leave {rel}: {CHANGED}")

    if settings is not None:
        before = copy.deepcopy(settings)
        _plan_settings(settings, added["settings"], lines)
        if added["settings"]["whole"] and _hollow(settings):
            lines.append(f"remove {SETTINGS}")
            ops.append(("file", SETTINGS))
            removed_files.append(SETTINGS)
        else:
            if settings != before:
                data = (json.dumps(settings, indent=2) + "\n").encode("utf-8")
                ops.append(("write", SETTINGS, data))
            if added["settings"]["whole"]:
                lines.append(f"leave {SETTINGS}: holds entries install did not write")

    if ignore_text is not None:
        new_text, removed_lines = _plan_gitignore(ignore_text, added["gitignore"], lines)
        if added["gitignore"]["whole"] and not any(part.strip() for part in new_text.split("\n")):
            lines.append(f"remove {GITIGNORE}")
            ops.append(("file", GITIGNORE))
            removed_files.append(GITIGNORE)
        else:
            if new_text != ignore_text:
                ops.append(("write", GITIGNORE, new_text.encode("utf-8")))
            if added["gitignore"]["whole"]:
                lines.append(f"leave {GITIGNORE}: holds lines install did not write")
        for pattern in removed_lines:
            if os.path.lexists(target / pattern.rstrip("/")):
                lines.append(f"leave {pattern}: its {GITIGNORE} line was removed")

    # The marker, then the record: the last files to go, so an interrupted run still has the
    # record to finish from.
    for rel in (MARKER, RECORD):
        if os.path.lexists(target / rel):
            lines.append(f"remove {rel}")
            ops.append(("file", rel))
            removed_files.append(rel)

    # A folder goes only when this run emptied it, deepest first.
    gone = set(removed_files)
    candidates = {
        ancestor.as_posix()
        for rel in removed_files
        for ancestor in PurePosixPath(rel).parents[:-1]
    }
    for folder in sorted(candidates, key=lambda name: (-name.count("/"), name)):
        if not (target / folder).is_dir():
            continue
        kept = [name for name in os.listdir(target / folder) if f"{folder}/{name}" not in gone]
        if kept:
            lines.append(f"leave {folder}/: not empty")
        else:
            lines.append(f"remove {folder}/")
            ops.append(("folder", folder))
            gone.add(folder)
    return None, {"lines": lines, "ops": ops}


def uninstall(target, apply=False):
    target = Path(target)
    refusals, plan = _plan_uninstall(target)
    if refusals:
        for message in refusals:
            print(f"uninstall refused: {message}", file=sys.stderr)
        return 1
    for line in plan["lines"]:
        print(line)
    if not apply:
        print("nothing written; re-run with --apply to make these changes")
        return 0

    for op in plan["ops"]:
        if op[0] == "file":
            _remove_file(target, op[1])
        elif op[0] == "write":
            _write_file(target, op[1], op[2])
        else:
            _remove_folder(target, op[1])
    removed = sum(line.startswith("remove ") for line in plan["lines"])
    left = sum(line.startswith("leave ") for line in plan["lines"])
    print(f"uninstalled from {target}: {removed} removed, {left} left. Commit the result.")
    return 0


def main(argv=None, root=ROOT, ask=None):
    parser = argparse.ArgumentParser(prog="template.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("manifest", help="rebuild .ai-context/manifest.json from the tree")
    installer = sub.add_parser("install", help="install the template into a git work tree")
    installer.add_argument("target", help="the project folder, at the top of a clean work tree")
    updater = sub.add_parser("update", help="bring an installed project up to this template")
    updater.add_argument("target", help="the project folder that installed the template")
    updater.add_argument(
        "--approve",
        action="append",
        default=[],
        metavar="PATH",
        help="approve the change to one protected file, named as update prints it (repeatable)",
    )
    remover = sub.add_parser("uninstall", help="take the template out of an installed project")
    remover.add_argument("target", help="the project folder, at the top of a clean work tree")
    remover.add_argument(
        "--apply",
        action="store_true",
        help="make the changes; without it, print what would be removed and left",
    )
    args = parser.parse_args(argv)

    if args.command == "install":
        return install(root, args.target, ask)
    if args.command == "update":
        return update(root, args.target, args.approve)
    if args.command == "uninstall":
        return uninstall(args.target, args.apply)

    manifest = build_manifest(root)
    target = Path(root) / RECORD
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(f"{len(manifest['files'])} managed files written to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], ask=_terminal_ask()))
