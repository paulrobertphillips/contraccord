"""The start-up inventory: what it reports, and what it must never touch.

Every fixture is built under `tmp_path` with exact byte contents, so every size below can be
worked out by hand. Each test pins a whole inventory dict, or the whole rendered bytes, never a
substring: a field that gained or lost an entry must fail the pin.
"""
from __future__ import annotations

import ast
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / ".ai-context" / "tools" / "start-up" / "inventory.py"

IDIOM = b'if __name__ == "__main__":\n    main()\n'
IDIOM_BYTES = 38  # 26 characters of the idiom line, a newline, then "    main()" and a newline
ENTRY = {"bytes": IDIOM_BYTES, "why": ["entry point"]}


@pytest.fixture
def mod():
    spec = importlib.util.spec_from_file_location("start_up_inventory", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write(root, rel, data=b""):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _folder(files, size, extensions, test_files=0):
    return {"kind": "folder", "files": files, "bytes": size, "extensions": extensions,
            "test_files": test_files}


def _file(size):
    return {"kind": "file", "bytes": size}


def _junction(target, link):
    """A link at `link` to `target`. A symbolic link needs a privilege this host's user lacks, so
    on Windows it is a directory junction (CPython's own `_winapi`), which behaves the same."""
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def _src_layout(root):
    _write(root, ".git/HEAD", b"ref: x\n")
    _write(root, ".gitignore", b"*.pyc\n")
    _write(root, ".venv/pyvenv.cfg", b"home = x\n")
    _write(root, ".venv/Scripts/python.exe", b"MZ")
    _write(root, "LICENSE", b"MIT\n")
    _write(root, "README.md", b"# r\n")
    _write(root, "pyproject.toml", b"[project]\n")
    _write(root, "data/raw/a.csv", b"a,b\n1,2\n")
    _write(root, "notebooks/n.ipynb", b"{}\n")
    _write(root, "results/.gitkeep", b"")
    _write(root, "src/crypto_risk_radar/__init__.py", b"")
    _write(root, "src/crypto_risk_radar/cli.py", IDIOM)
    _write(root, "src/crypto_risk_radar/pipelines/__init__.py", b"")
    _write(root, "src/crypto_risk_radar/pipelines/run_batch.py", b"")
    _write(root, "src/crypto_project_risk_radar.egg-info/PKG-INFO", b"Name: x\n")
    _write(root, "tests/test_io_smoke.py", b"def test_x():\n    pass\n")


SRC_EXPECTED = {
    "top_level": {
        ".gitignore": _file(6),
        "LICENSE": _file(4),
        "README.md": _file(4),
        "pyproject.toml": _file(10),
        "data": _folder(1, 8, {".csv": 1}),
        "notebooks": _folder(1, 3, {".ipynb": 1}),
        "results": _folder(1, 0, {"": 1}),
        "src": _folder(5, 46, {".py": 4, "": 1}),
        "tests": _folder(1, 23, {".py": 1}, test_files=1),
    },
    "packages": ["src/crypto_risk_radar"],
    "interpreters": {".venv": [".venv/Scripts/python.exe"]},
    "flagged": {
        ".gitignore": {"bytes": 6, "why": ["ignore file"]},
        "README.md": {"bytes": 4, "why": ["readme"]},
        "pyproject.toml": {"bytes": 10, "why": ["manifest"]},
        "src/crypto_risk_radar/cli.py": ENTRY,
    },
    "links": [],
    "pruned": {".git": "git", ".venv": "venv"},
}


def test_a_src_layout_is_classified(mod, tmp_path):
    """Breaks if a src-layout package, its virtual environment or its entry point is misreported,
    or if the egg-info folder (which holds no `__init__.py`) is taken for a package."""
    _src_layout(tmp_path)
    assert mod.inventory(tmp_path) == SRC_EXPECTED


def test_a_flat_layout_is_classified(mod, tmp_path):
    """Breaks if a flat package, the rule that a subpackage is not a root, the test-file patterns,
    the top-level-only prune of the development system's folders, or the POSIX interpreter form
    goes wrong."""
    _write(tmp_path, ".git/HEAD", b"ref: x\n")
    _write(tmp_path, ".venv/pyvenv.cfg", b"home = x\n")
    _write(tmp_path, ".venv/bin/python", b"#!\n")
    _write(tmp_path, ".ai-context/tools/x/tool.py", IDIOM)
    _write(tmp_path, "tasks/t/probe.py", IDIOM)
    _write(tmp_path, "CLAUDE.md", b"# c\n")
    _write(tmp_path, "pytest.ini", b"[pytest]\n")
    _write(tmp_path, "adts/__init__.py", b"")
    _write(tmp_path, "adts/engine/__init__.py", b"")
    _write(tmp_path, "adts/engine/gate.py", b"x = 1\n")
    _write(tmp_path, "ops/run.py", IDIOM)
    _write(tmp_path, "ops/tasks/job.py", IDIOM)
    _write(tmp_path, "config/limits.yaml", b"a: 1\n")
    _write(tmp_path, "config/map.csv", b"a,b\n")
    _write(tmp_path, "tests/conftest.py", b"import pytest\n")
    _write(tmp_path, "tests/test_a.py", b"x = 1\n")
    _write(tmp_path, "tests/b_test.py", b"x = 1\n")
    _write(tmp_path, "tests/TEST_upper.py", b"x = 1\n")
    _write(tmp_path, "tests/contest.py", b"x = 1\n")
    _write(tmp_path, "tests/test_notes.md", b"n\n")
    _write(tmp_path, "docs/a.md", b"# a\n")
    assert mod.inventory(tmp_path) == {
        "top_level": {
            "CLAUDE.md": _file(4),
            "pytest.ini": _file(9),
            "adts": _folder(3, 6, {".py": 3}),
            "ops": _folder(2, 76, {".py": 2}),
            "config": _folder(2, 9, {".yaml": 1, ".csv": 1}),
            "tests": _folder(6, 40, {".py": 5, ".md": 1}, test_files=2),
            "docs": _folder(1, 4, {".md": 1}),
        },
        "packages": ["adts"],
        "interpreters": {".venv": [".venv/bin/python"]},
        "flagged": {
            "CLAUDE.md": {"bytes": 4, "why": ["instructions"]},
            "pytest.ini": {"bytes": 9, "why": ["test config"]},
            "ops/run.py": ENTRY,
            "ops/tasks/job.py": ENTRY,
            "tests/conftest.py": {"bytes": 14, "why": ["test config"]},
        },
        "links": [],
        "pruned": {".git": "git", ".venv": "venv", ".ai-context": "development system",
                   "tasks": "development system"},
    }


def test_an_empty_repository_is_classified(mod, tmp_path):
    """Breaks if `.git` is walked, or if an empty tree yields anything. A repository has a `.git`,
    so it is the one entry; no git command is run."""
    _write(tmp_path, ".git/HEAD", b"ref: x\n")
    assert mod.inventory(tmp_path) == {
        "flagged": {}, "interpreters": {}, "links": [], "packages": [],
        "pruned": {".git": "git"}, "top_level": {},
    }


ROOT_PLANTED = [
    "pyproject.toml", "setup.cfg", "setup.py", "requirements.txt", "requirements-dev.txt",
    "pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "tox.ini", "README",
    "README.rst", "CLAUDE.md", ".cursorrules", ".windsurfrules", ".clinerules", ".gitignore",
]
ROOT_WHY = {
    "pyproject.toml": ["manifest"], "setup.cfg": ["manifest", "test config"],
    "setup.py": ["manifest"], "requirements.txt": ["manifest"],
    "requirements-dev.txt": ["manifest"], "pytest.toml": ["test config"],
    ".pytest.toml": ["test config"], "pytest.ini": ["test config"],
    ".pytest.ini": ["test config"], "tox.ini": ["test config"], "README": ["readme"],
    "README.rst": ["readme"], "CLAUDE.md": ["instructions"], ".cursorrules": ["instructions"],
    ".windsurfrules": ["instructions"], ".clinerules": ["instructions"],
    ".gitignore": ["ignore file"],
}
STRING_IDIOM = b"x = 'if __name__ == \"__main__\":'\n"  # 33 bytes: the idiom inside a string


def test_each_flag_rule_and_its_decoys(mod, tmp_path):
    """Breaks if any entry of a flag table, the root-only rule, the empty-file rule, the
    start-of-line anchor of the idiom, or the any-depth prune of `.git` and virtual environments
    is lost."""
    for name in ROOT_PLANTED:
        _write(tmp_path, name, b"x\n")
    _write(tmp_path, "pkg/__main__.py", IDIOM)
    _write(tmp_path, "deep/x/conftest.py", b"x\n")
    _write(tmp_path, ".github/workflows/ci.yml", b"x\n")
    _write(tmp_path, ".github/workflows/rel.yaml", b"x\n")
    _write(tmp_path, ".github/copilot-instructions.md", b"x\n")
    # Decoys: none of these is flagged.
    _write(tmp_path, "AGENTS.md", b"")
    _write(tmp_path, "pkg2/__main__.py", b"")
    _write(tmp_path, "src/pyproject.toml", b"x\n")
    _write(tmp_path, "docs/README.md", b"x\n")
    _write(tmp_path, ".github/workflows/notes.md", b"x\n")
    _write(tmp_path, "doc_example.py", STRING_IDIOM)
    _write(tmp_path, "vendor/lib/.git/hooks/pre.py", IDIOM)
    _write(tmp_path, "tools/env/pyvenv.cfg", b"x\n")

    top_level = {name: _file(2) for name in ROOT_PLANTED}
    top_level.update({
        "AGENTS.md": _file(0),
        "doc_example.py": _file(33),
        "pkg": _folder(1, 38, {".py": 1}),
        "deep": _folder(1, 2, {".py": 1}),
        ".github": _folder(4, 8, {".yml": 1, ".yaml": 1, ".md": 2}),
        "pkg2": _folder(1, 0, {".py": 1}),
        "src": _folder(1, 2, {".toml": 1}),
        "docs": _folder(1, 2, {".md": 1}),
        "vendor": _folder(0, 0, {}),
        "tools": _folder(0, 0, {}),
    })
    flagged = {name: {"bytes": 2, "why": why} for name, why in ROOT_WHY.items()}
    flagged.update({
        "pkg/__main__.py": ENTRY,
        "deep/x/conftest.py": {"bytes": 2, "why": ["test config"]},
        ".github/workflows/ci.yml": {"bytes": 2, "why": ["ci"]},
        ".github/workflows/rel.yaml": {"bytes": 2, "why": ["ci"]},
        ".github/copilot-instructions.md": {"bytes": 2, "why": ["instructions"]},
    })
    assert mod.inventory(tmp_path) == {
        "top_level": top_level,
        "packages": [],
        "interpreters": {"tools/env": []},
        "flagged": flagged,
        "links": [],
        "pruned": {"vendor/lib/.git": "git", "tools/env": "venv"},
    }


def test_the_output_does_not_depend_on_listing_order(mod, tmp_path, monkeypatch):
    """Breaks if any list or key in the output follows the filesystem's order. NTFS lists
    case-insensitively, which is the order this fixture separates from code-point order."""
    repo = tmp_path.resolve() / "repo"
    outside = tmp_path.resolve() / "outside"
    outside.mkdir()
    _write(repo, "Zpkg/__init__.py", b"")
    _write(repo, "apkg/__init__.py", b"")
    _write(repo, "B.py", IDIOM)
    _write(repo, "a.py", IDIOM)
    _junction(outside, repo / "a-link")
    _junction(outside, repo / "Z-link")
    expected = "\n".join([
        "{",
        '  "flagged": {',
        '    "B.py": {',
        '      "bytes": 38,',
        '      "why": [',
        '        "entry point"',
        "      ]",
        "    },",
        '    "a.py": {',
        '      "bytes": 38,',
        '      "why": [',
        '        "entry point"',
        "      ]",
        "    }",
        "  },",
        '  "interpreters": {},',
        '  "links": [',
        '    "Z-link",',
        '    "a-link"',
        "  ],",
        '  "packages": [',
        '    "Zpkg",',
        '    "apkg"',
        "  ],",
        '  "pruned": {},',
        '  "top_level": {',
        '    "B.py": {',
        '      "bytes": 38,',
        '      "kind": "file"',
        "    },",
        '    "Zpkg": {',
        '      "bytes": 0,',
        '      "extensions": {',
        '        ".py": 1',
        "      },",
        '      "files": 1,',
        '      "kind": "folder",',
        '      "test_files": 0',
        "    },",
        '    "a.py": {',
        '      "bytes": 38,',
        '      "kind": "file"',
        "    },",
        '    "apkg": {',
        '      "bytes": 0,',
        '      "extensions": {',
        '        ".py": 1',
        "      },",
        '      "files": 1,',
        '      "kind": "folder",',
        '      "test_files": 0',
        "    }",
        "  }",
        "}",
        "",
    ]).encode("ascii")
    assert mod.render(mod.inventory(repo)) == expected

    real = os.scandir

    class Reversed:
        def __init__(self, path):
            self._scan = real(path)

        def __enter__(self):
            return iter(list(self._scan)[::-1])

        def __exit__(self, *exc):
            self._scan.close()

    monkeypatch.setattr(os, "scandir", Reversed)
    assert mod.render(mod.inventory(repo)) == expected


def test_a_link_out_of_the_target_is_neither_followed_nor_read(mod, tmp_path, monkeypatch):
    """Breaks if the inventory reports or reads anything outside its target. The recorder proves
    a read would be seen: its one expected entry is the file inside the target."""
    repo = tmp_path.resolve() / "repo"
    outside = tmp_path.resolve() / "outside"
    _write(repo, "in.py", IDIOM)
    _write(outside, "pyproject.toml", b"x\n")
    _write(outside, "tool.py", IDIOM)
    _junction(outside, repo / "out")

    reads = []
    real = mod._read_text

    def recorder(path):
        reads.append(Path(path).resolve())
        return real(path)

    monkeypatch.setattr(mod, "_read_text", recorder)
    assert mod.inventory(repo) == {
        "top_level": {"in.py": _file(IDIOM_BYTES)},
        "packages": [],
        "interpreters": {},
        "flagged": {"in.py": ENTRY},
        "links": ["out"],
        "pruned": {},
    }
    assert reads == [(repo / "in.py").resolve()]


def test_a_link_loop_terminates(mod, tmp_path):
    """Breaks if the walk follows a link back into itself: a default `os.walk` descended such a
    junction 52 levels before it was stopped."""
    repo = tmp_path.resolve() / "repo"
    _write(repo, "sub/f.py", IDIOM)
    _junction(repo, repo / "sub" / "loop")
    assert mod.inventory(repo) == {
        "top_level": {"sub": _folder(1, IDIOM_BYTES, {".py": 1})},
        "packages": [],
        "interpreters": {},
        "flagged": {"sub/f.py": ENTRY},
        "links": ["sub/loop"],
        "pruned": {},
    }


def _installed_fixture(tmp_path):
    """Test 1's repository with the script copied in where install puts it, and an empty folder
    to run from."""
    repo = tmp_path / "repo"
    _src_layout(repo)
    copied = repo / ".ai-context" / "tools" / "start-up" / "inventory.py"
    copied.parent.mkdir(parents=True)
    shutil.copyfile(SCRIPT, copied)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    return repo, copied, elsewhere


def _run(copied, cwd):
    return subprocess.run([sys.executable, "-I", str(copied)], cwd=cwd, capture_output=True)


def test_two_runs_print_the_same_bytes(mod, tmp_path):
    """Breaks if the output carries anything that changes between runs, if line endings are
    translated on Windows, or if the root comes from the working directory rather than the
    script's location."""
    _, copied, elsewhere = _installed_fixture(tmp_path)
    first = _run(copied, elsewhere)
    second = _run(copied, elsewhere)
    expected = dict(SRC_EXPECTED)
    # The copied script's own folder is the development system's, so it is pruned.
    expected["pruned"] = {**SRC_EXPECTED["pruned"], ".ai-context": "development system"}
    assert (first.returncode, first.stderr) == (0, b"")
    assert (second.returncode, second.stderr) == (0, b"")
    assert first.stdout == second.stdout == mod.render(expected)
    assert b"\r" not in first.stdout


def _snapshot(root):
    return {p.relative_to(root).as_posix(): (p.read_bytes() if p.is_file() else None)
            for p in sorted(root.rglob("*"))}


def test_a_run_writes_nothing_into_the_target(tmp_path):
    """Breaks if the tool writes a cache, a report or anything else into the project."""
    repo, copied, elsewhere = _installed_fixture(tmp_path)
    before = _snapshot(repo)
    assert _run(copied, elsewhere).returncode == 0
    assert _snapshot(repo) == before


@pytest.mark.parametrize("argv", [["CANARY-inventory"], [""]])
def test_any_argument_is_refused(mod, capsys, argv):
    """Breaks if an argument is taken as a target (the one-command, one-behaviour form is lost)
    or if caller text is echoed."""
    assert mod.main(argv) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == mod.REFUSAL + "\n"
    assert "CANARY" not in captured.err


def test_the_tool_imports_only_what_it_needs():
    """Breaks if the tool gains `subprocess` (so git), a network module or any third-party
    import. The static offline scan does not see a subprocess call; this does."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module.split(".")[0])
    assert imported == {"__future__", "fnmatch", "json", "os", "pathlib", "re", "sys"}
