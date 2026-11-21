"""The template's own tool: it records what the template owns.

Run from a template checkout (never from a project that installed the template):

    python .ai-context/tools/template/template.py manifest
    python .ai-context/tools/template/template.py install <target>
    python .ai-context/tools/template/template.py update <target> [--approve <path>]...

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
settings cannot be merged or conflict with the template's, or a managed path already exists with
different content. It then writes the managed files the target lacks, the seeds it lacks, the
merged settings and ignore file, and the record (the template's manifest, verbatim), runs four
checks (files, settings, project settings, interpreter) and only if all pass writes the marker
`.ai-context/installed`, last. A failed check exits 3 with no marker; the record is already
there, so a second install refuses. It never runs a git write and never runs the suite.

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
record (the template's manifest, verbatim), and last, after the same four checks install runs,
the marker. A failed check exits 3 with no marker; a re-run finishes an interrupted update. Seeds,
`.ai-context/project.json` and `permissions.allow` are never written, and nothing is deleted: a
path the template no longer manages is listed and left in place.

Limits of update. It cannot tell a folder that never installed the template from a failed install
with no record, so it needs no git work tree and does not check one. A repair never writes a seed:
a failed install that lacks one is finished by reverting it with git and installing again. A
settings entry the template dropped is neither reported nor removed. Settings are re-serialised
with a two-space indent whenever update adds an entry to them.

The classes (the milestone plan's file classes):

- managed: install copies it and update replaces it. Every file not in another class. These, and
  only these, are in the manifest.
- seed: install copies it only where the target has none; update never writes it.
- merged: install and update merge it into the target's own (settings and ignore file).
- not shipped: belongs to the template repository and never reaches a project.
- the record: the manifest itself, which cannot hold its own checksum.

The checksum is sha256 over the file's bytes with every CRLF turned into LF, so a Windows checkout
and any other checkout of one commit give one answer. Known limit: two files that differ only in
line endings are the same file to the manifest, and so is a binary file that differs only where it
holds a CRLF against an LF.

The walk reads the working tree, minus `.git` and the ignore lists below, and does not ask git for
the tracked list: inside an exported copy of the template that sits under another repository, git
answers from the outer one and returns nothing without an error. A file in the tree that git does
not track is listed as managed, and the manifest test then fails in the next fresh checkout.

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
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[3]

VERSION = "0.1.0"
RECORD = ".ai-context/manifest.json"
GIT = "git"
MARKER = ".ai-context/installed"
PROJECT = ".ai-context/project.json"
SETTINGS = ".claude/settings.json"
GITIGNORE = ".gitignore"

# Install copies a seed only where the target has none; update never writes one.
SEEDS = (
    "CLAUDE.md",
    ".ai-context/project.json",
    ".ai-context/SESSION.md",
    ".ai-context/principles.md",
    ".ai-context/open-work.md",
    ".ai-context/ideas/log.md",
    ".ai-context/tools/APPROVED.md",
    "pytest.ini",
)
MERGED = (".claude/settings.json", ".gitignore")
NOT_SHIPPED_PATHS = ("README.md", "LICENSE")
NOT_SHIPPED_FOLDER = ".ai-context/tools/template"
TEMPLATE_SCRIPT = NOT_SHIPPED_FOLDER + "/template.py"
READER = ".ai-context/tools/project-settings/project_settings.py"
# A template-only test is named so, to be covered without a list to edit.
NOT_SHIPPED_TEST_PREFIX = "tests/test_template_"

# What the walk skips besides `.git`. A test holds these equal to the template's ignore file.
IGNORED_DIRS = ("tasks", "__pycache__", ".pytest_cache", ".venv")
IGNORED_PATHS = (".claude/settings.local.json",)


def _skipped_dir(name):
    return name == ".git" or name in IGNORED_DIRS


def walk(root):
    """Every file under `root` as a sorted POSIX relative path, minus what is not shipped by
    nature: `.git`, the ignored directories at any depth and the ignored paths."""
    root = Path(root)
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _skipped_dir(d)]
        for name in filenames:
            if name == ".git":
                continue
            rel = (Path(dirpath) / name).relative_to(root).as_posix()
            if rel in IGNORED_PATHS:
                continue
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


def file_sha256(path):
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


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


def _git_problems(target):
    try:
        top = _git(target, "rev-parse", "--show-toplevel")
    except OSError as error:
        return [f"git could not be run: {error}"]
    if top.returncode != 0:
        return [f"{target} is not a git work tree"]
    top_path = top.stdout.strip()
    if not _same_folder(top_path, target):
        return [
            f"{target} is inside the work tree at {top_path}; install at the work tree's top "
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
            f"{target} has uncommitted changes or untracked files, so the install could not be "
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


def _settings_plan(root, target, template_settings):
    """The settings merge both commands run: (refusal messages, None) or (None, (the bytes to
    write or None when the target's settings already hold everything, the template's settings
    with the target's interpreter, that interpreter))."""
    reader = _reader(root)
    try:
        template_interpreter = reader.load(root / PROJECT).interpreter
        if (target / PROJECT).exists():
            target_interpreter = reader.load(target / PROJECT).interpreter
        else:
            target_interpreter = template_interpreter
    except reader.ProjectSettingsError as error:
        return [str(error)], None

    substituted = substitute_interpreter(
        template_settings, template_interpreter, target_interpreter
    )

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
        if merged != parsed:
            settings_bytes = (json.dumps(merged, indent=2) + "\n").encode("utf-8")
    else:
        merged, _ = merge_settings(None, substituted)
        settings_bytes = (json.dumps(merged, indent=2) + "\n").encode("utf-8")
    return None, (settings_bytes, substituted, target_interpreter)


def _gitignore_bytes(root, target):
    """The target's ignore file with the template's missing lines appended, as bytes, or None when
    none is missing."""
    ignore_path = target / GITIGNORE
    current = ignore_path.read_bytes().decode("utf-8") if ignore_path.exists() else ""
    template_ignore = (root / GITIGNORE).read_bytes().decode("utf-8")
    merged_ignore = merge_gitignore(current, template_ignore)
    if merged_ignore is None:
        return None
    return merged_ignore.encode("utf-8")


def _prepare(root, target):
    """Every decision install makes before it writes: (refusal messages, None) or (None, plan)."""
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

    refusals, settings_plan = _settings_plan(root, target, template_settings)
    if refusals:
        return refusals, None
    settings_bytes, substituted, target_interpreter = settings_plan

    writes = []
    collisions = []
    for rel, entry in recorded["files"].items():
        dest = target / rel
        if not dest.exists():
            writes.append((rel, (root / rel).read_bytes()))
        elif not dest.is_file() or file_sha256(dest) != entry["sha256"]:
            collisions.append(rel)
    if collisions:
        return [
            f"{target}: already exists with different content: {', '.join(sorted(collisions))}"
        ], None
    managed_count = len(writes)

    for rel in SEEDS:
        if not (target / rel).exists():
            writes.append((rel, (root / rel).read_bytes()))
    seed_count = len(writes) - managed_count

    if settings_bytes is not None:
        writes.append((SETTINGS, settings_bytes))

    ignore_bytes = _gitignore_bytes(root, target)
    if ignore_bytes is not None:
        writes.append((GITIGNORE, ignore_bytes))

    writes.append((RECORD, (root / RECORD).read_bytes()))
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


def install(root, target):
    root, target = Path(root), Path(target)
    refusals, plan = _prepare(root, target)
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


def _read_install_record(target):
    """The target's record as (version tuple, {rel: sha256}); raises on any damage."""
    data = json.loads((target / RECORD).read_text(encoding="utf-8"))
    version = _version_tuple(data["version"])
    files = {rel: entry["sha256"] for rel, entry in data["files"].items()}
    return version, files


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

    old_version, old = None, {}
    if has_record:
        try:
            old_version, old = _read_install_record(target)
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

    refusals, settings_plan = _settings_plan(root, target, template_settings)
    if refusals:
        return refusals, None
    settings_bytes, substituted, interpreter = settings_plan

    stops = []
    diffs = []
    writes = []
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
        blocker = next(
            (p for p in reversed(PurePosixPath(rel).parents[:-1])
             if (target / p).exists() and not (target / p).is_dir()),
            None,
        )
        if blocker is not None:
            stops.append(f"local edit: {blocker.as_posix()} is not a folder in the target, so {rel} cannot be written")
            continue
        if path.exists() and not path.is_file():
            stops.append(f"local edit: {rel} is not a file in the target")
            continue
        current = file_sha256(path) if path.exists() else None
        if current == entry["sha256"]:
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
    ignore_bytes = _gitignore_bytes(root, target)
    if ignore_bytes is not None:
        writes.append((GITIGNORE, ignore_bytes))
    record_bytes = (root / RECORD).read_bytes()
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


def main(argv=None, root=ROOT):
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
    args = parser.parse_args(argv)

    if args.command == "install":
        return install(root, args.target)
    if args.command == "update":
        return update(root, args.target, args.approve)

    manifest = build_manifest(root)
    target = Path(root) / RECORD
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(f"{len(manifest['files'])} managed files written to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
