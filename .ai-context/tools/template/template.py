"""The template's own tool: it records what the template owns.

Run from a template checkout (never from a project that installed the template):

    python .ai-context/tools/template/template.py manifest

`manifest` walks the checkout, sorts every file into exactly one class and writes
`.ai-context/manifest.json`: a version and, for each managed file, its sha256 and whether update
must stop for the owner's approval before replacing it. Install and update (later slices) read
that record and the class lists below.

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
import hashlib
import json
import os
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[3]

VERSION = "0.1.0"
RECORD = ".ai-context/manifest.json"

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


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(prog="template.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("manifest", help="rebuild .ai-context/manifest.json from the tree")
    parser.parse_args(argv)

    manifest = build_manifest(root)
    target = Path(root) / RECORD
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(f"{len(manifest['files'])} managed files written to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
