"""List what an existing codebase holds, so start-up's proposal starts from facts.

Run with no argument, it inventories the project it is installed in (the folder three levels above
this file) and prints one JSON document to standard output, as bytes. It makes no model call and no
network call, and writes nothing to disk. Any argument, an empty one included, is refused with exit
code 2 and a fixed message that does not echo it: one command with one behaviour, and no path that
could point the tool outside its project.

The walk.
- An explicit stack over `os.scandir`, never `os.walk`, which follows Windows directory junctions
  without end.
- Every entry, file or folder, is first tested with one rule: its resolved path differs from its
  lexical path. A link is listed in `links` and is never counted, descended or read. Its target is
  not recorded, because it may be an absolute path carrying a user name.
- A folder named `.git`, at any depth, is pruned as "git".
- A folder holding a file or link named `pyvenv.cfg`, at any depth, is pruned as "venv" and
  recorded in `interpreters`.
- A top-level folder named `tasks` or `.ai-context` is pruned as "development system". Both belong
  to the development system, not to the project.

What is read. Directory listings, file sizes from `lstat`, `resolve()`, `lexists`, and the text of
non-empty `.py` files (UTF-8, undecodable bytes replaced) for the entry-point idiom, all through
`_read_text`. Nothing else is opened: not `pyvenv.cfg`, not `pyproject.toml`, not `.gitignore`.

The output, one JSON object with sorted keys. Every path is relative to the root and written with
"/". There are no absolute paths, no times and no link targets.
- `top_level`: each top-level entry that is not pruned and not a link. A file is
  `{"kind": "file", "bytes": n}`. A folder is
  `{"kind": "folder", "files": n, "bytes": n, "extensions": {suffix: count}, "test_files": n}`,
  counted over everything under it that is not pruned and not a link. An `extensions` key is the
  file name's suffix as written, not lower-cased; a name with none counts under "". `test_files`
  counts names matching `test_*.py` or `*_test.py`, case-sensitively on every host. No folder is
  labelled code, data or docs: the counts are the facts, and the proposal reads them.
- `packages`: every folder holding `__init__.py` whose parent holds none, sorted. A path under
  `src/` is a src layout and a top-level path is a flat one.
- `interpreters`: each virtual environment's path, mapped to those of `<venv>/Scripts/python.exe`
  and `<venv>/bin/python` that exist, in that order. No version is reported.
- `flagged`: files worth reading, each mapped to `{"bytes": n, "why": [reasons]}`. The reasons are
  in rule-table order, without repeats. A file of 0 bytes is never flagged. There is no cap.
  - Root names, matched at the root only: "manifest" (`pyproject.toml`, `setup.cfg`, `setup.py`,
    `requirements*.txt`); "test config" (`pytest.toml`, `.pytest.toml`, `pytest.ini`,
    `.pytest.ini`, `tox.ini`, `setup.cfg`); "readme" (`README`, `README.*`); "instructions"
    (`CLAUDE.md`, `AGENTS.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`); "ignore file"
    (`.gitignore`).
  - Names at any depth: `conftest.py` ("test config") and `__main__.py` ("entry point").
  - Paths: `.github/workflows/*.yml` and `.github/workflows/*.yaml` ("ci");
    `.github/copilot-instructions.md` ("instructions").
  - Content: a `.py` file with a line starting `if __name__ == "__main__":` is an "entry point".
- `links`: sorted relative paths of the links not followed.
- `pruned`: each pruned folder's path, mapped to "git", "venv" or "development system".

Limits.
- Ignored files are counted where they are not pruned, for example `data/` or `results/`.
- Namespace packages (PEP 420) are not found.
- A virtual environment outside the project is not found.
- The idiom written as `'__main__' == __name__` is missed.
- `[project.scripts]` targets are not resolved; the manifest is flagged for the reader to open.
- `fnmatchcase`'s `*` also matches "/", so a path pattern can match deeper than intended.
- Sizes are working-tree bytes and depend on line-ending settings, so two checkouts of one commit
  can differ. Two runs on one host give identical bytes.
- An unreadable folder raises, and the run exits 1 with a traceback.
- A `CLAUDE.md` may be the one install copied in, not the project's own.
- Run and tested on Python 3.14 and on Windows only.

Stdlib only.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import sys
from pathlib import Path, PurePath

ROOT = Path(__file__).resolve().parents[3]
REFUSAL = "inventory.py takes no arguments; it inventories the project it is installed in."
REFUSED = 2

DEVELOPMENT_SYSTEM = ("tasks", ".ai-context")
TEST_FILE_PATTERNS = ("test_*.py", "*_test.py")
INTERPRETER_PATHS = ("Scripts/python.exe", "bin/python")

# Table order is the order a file's reasons are reported in.
ROOT_NAMES = (
    ("manifest", ("pyproject.toml", "setup.cfg", "setup.py", "requirements*.txt")),
    ("test config", ("pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "tox.ini", "setup.cfg")),
    ("readme", ("README", "README.*")),
    ("instructions", ("CLAUDE.md", "AGENTS.md", ".cursorrules", ".windsurfrules", ".clinerules")),
    ("ignore file", (".gitignore",)),
)
ANY_DEPTH_NAMES = (("test config", "conftest.py"), ("entry point", "__main__.py"))
PATHS = (
    ("ci", (".github/workflows/*.yml", ".github/workflows/*.yaml")),
    ("instructions", (".github/copilot-instructions.md",)),
)
ENTRY_POINT_IDIOM = re.compile(r"^if\s+__name__\s*==\s*['\"]__main__['\"]\s*:", re.MULTILINE)


def _read_text(path) -> str:
    """The one place a file's content is read."""
    return Path(path).read_bytes().decode("utf-8", errors="replace")


def _matches(name: str, patterns) -> bool:
    return any(fnmatch.fnmatchcase(name, p) for p in patterns)


def _why(rel: str, name: str, path: str) -> list[str]:
    why: list[str] = []

    def add(reason: str) -> None:
        if reason not in why:
            why.append(reason)

    if "/" not in rel:
        for reason, patterns in ROOT_NAMES:
            if _matches(name, patterns):
                add(reason)
    for reason, fixed in ANY_DEPTH_NAMES:
        if name == fixed:
            add(reason)
    for reason, patterns in PATHS:
        if _matches(rel, patterns):
            add(reason)
    if name.endswith(".py") and ENTRY_POINT_IDIOM.search(_read_text(path)):
        add("entry point")
    return why


def inventory(root) -> dict:
    root = Path(root).resolve()
    top_level: dict = {}
    interpreters: dict = {}
    flagged: dict = {}
    links: list = []
    pruned: dict = {}
    init_dirs: dict = {}  # a dict, not a set: keeps walk order, which the final sort must undo

    stack = [(str(root), "")]
    while stack:
        folder, rel = stack.pop()
        with os.scandir(folder) as scan:
            entries = list(scan)
        for entry in entries:
            name = entry.name
            erel = rel + "/" + name if rel else name
            lexical = Path(entry.path)
            if lexical.resolve() != lexical:
                links.append(erel)
                continue
            if entry.is_dir(follow_symlinks=False):
                if name == ".git":
                    pruned[erel] = "git"
                elif os.path.lexists(os.path.join(entry.path, "pyvenv.cfg")):
                    pruned[erel] = "venv"
                    interpreters[erel] = [
                        erel + "/" + c
                        for c in INTERPRETER_PATHS
                        if os.path.lexists(os.path.join(entry.path, *c.split("/")))
                    ]
                elif not rel and name in DEVELOPMENT_SYSTEM:
                    pruned[erel] = "development system"
                else:
                    if not rel:
                        top_level[name] = {
                            "kind": "folder", "files": 0, "bytes": 0, "extensions": {}, "test_files": 0,
                        }
                    stack.append((entry.path, erel))
                continue
            size = entry.stat(follow_symlinks=False).st_size
            if not rel:
                top_level[name] = {"kind": "file", "bytes": size}
            else:
                stats = top_level[erel.split("/", 1)[0]]
                stats["files"] += 1
                stats["bytes"] += size
                suffix = PurePath(name).suffix
                stats["extensions"][suffix] = stats["extensions"].get(suffix, 0) + 1
                if _matches(name, TEST_FILE_PATTERNS):
                    stats["test_files"] += 1
                if name == "__init__.py":
                    init_dirs[rel] = None
            if size:
                why = _why(erel, name, entry.path)
                if why:
                    flagged[erel] = {"bytes": size, "why": why}

    packages = sorted(d for d in init_dirs if d.rpartition("/")[0] not in init_dirs)
    return {
        "top_level": top_level,
        "packages": packages,
        "interpreters": interpreters,
        "flagged": flagged,
        "links": sorted(links),
        "pruned": pruned,
    }


def render(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("ascii")


def main(argv: list[str]) -> int:
    if argv:
        sys.stderr.write(REFUSAL + "\n")
        return REFUSED
    sys.stdout.buffer.write(render(inventory(ROOT)))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
