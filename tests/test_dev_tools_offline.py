"""Dev tools under .ai-context/tools/ and the tests the template's manifest manages must not import a
network module.

The tools state that they make no network call, and the template promises that every one of its
tests runs offline. No other check reads either: a project's own boundary check, where it has one,
covers the project's code. A dev tool or a test that reached for socket or requests would otherwise
go unseen.

The module list and the import walk are this file's own, so the check runs with no project
test beside it. A project that keeps a list of its own keeps the two equal itself.

The tests scanned are the ones .ai-context/manifest.json lists under tests/, not every file there:
a project that installs the template keeps its own tests in tests/, and they are the project's
business, not this scan's.

Two known limits. A test that reaches the network without importing a network module, such as a
subprocess call to curl, is not caught. And the template's own tests named tests/test_template_*,
which install does not ship and the manifest therefore does not list, are not scanned; the script
they drive is a tool under .ai-context/tools/, and is.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def scanned_files(root: Path) -> list[Path]:
    """Every .py file under .ai-context/tools/, then every path the manifest lists under tests/."""
    tools = sorted((root / ".ai-context" / "tools").rglob("*.py"))
    manifest = json.loads((root / ".ai-context" / "manifest.json").read_text(encoding="utf-8"))
    tests = sorted(root / rel for rel in manifest["files"] if rel.startswith("tests/"))
    return tools + tests


SCANNED = scanned_files(REPO)

NETWORK_MODULES = {
    "urllib.request", "http.client", "smtplib", "socket",
    "requests", "httpx", "aiohttp",
}


def _imported_modules(path: Path) -> set[str]:
    """Every name that `import X`, `import X.Y` or `from X import Y` binds,
    both the dotted name and each of its prefixes, so `from urllib import
    request` and `import urllib.request` are indistinguishable to the check -
    both make `urllib.request.urlopen` reachable from this file."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                parts = alias.name.split(".")
                for i in range(1, len(parts) + 1):
                    modules.add(".".join(parts[:i]))
        elif isinstance(node, ast.ImportFrom):
            if node.level or node.module is None:   # a relative import: this package
                continue
            modules.add(node.module)
            for alias in node.names:
                modules.add(f"{node.module}.{alias.name}")
    return modules


def test_dev_tool_scan_is_not_empty():
    """Breaks if the glob finds nothing, which would make the parametrized scan vanish silently."""
    assert any(p.is_relative_to(REPO / ".ai-context" / "tools") for p in SCANNED), SCANNED


@pytest.mark.parametrize("path", SCANNED, ids=lambda p: p.relative_to(REPO).as_posix())
def test_dev_tool_imports_no_network_module(path):
    """Breaks if a dev tool under .ai-context/tools/ or a test the manifest manages imports a
    network module: the template's tools make no network call and its tests run offline."""
    hit = _imported_modules(path) & NETWORK_MODULES
    assert not hit, f"{path.relative_to(REPO)} imports network modules: {hit}"


def test_the_scan_includes_the_test_files():
    """Breaks if the argument values the scan test is actually parametrised over are not exactly
    what scanned_files finds in this tree, or leave out this file: a decorator fed a hand-written
    list, the tools alone or a glob of tests/ would then scan the wrong files, and cases would
    vanish or appear silently. Reads the parametrize mark itself. Which files scanned_files selects
    is not checked here; the planted-tree test below checks that."""
    marks = [m for m in test_dev_tool_imports_no_network_module.pytestmark
             if m.name == "parametrize"]
    assert len(marks) == 1, marks
    scanned = list(marks[0].args[1])
    assert scanned == scanned_files(REPO), scanned
    assert Path(__file__).resolve() in scanned, scanned


def test_the_scan_reads_managed_tests_and_skips_project_tests(tmp_path):
    """Breaks if scanned_files reads a test the manifest does not list, takes a managed file from
    outside tests/, scans a .py file under .ai-context/ outside tools/, or drops the tools or the
    managed tests. A project that installs the template keeps its own tests in tests/, and one
    that imports a network module to mock a client would otherwise fail the template's scan; a
    tool's or a managed test's network import would go unseen if either half were dropped."""
    files = {
        ".ai-context/tools/planted/tool.py": "import socket\n",
        "tests/test_managed.py": "import requests\n",
        "tests/test_project.py": "import socket\n",
        ".ai-context/loop.md": "not python at all\n",
        ".ai-context/other/stray.py": "import socket\n",
    }
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    listed = [".ai-context/loop.md", ".ai-context/tools/planted/tool.py", "tests/test_managed.py"]
    (tmp_path / ".ai-context" / "manifest.json").write_text(
        json.dumps({"files": {rel: {} for rel in listed}}), encoding="utf-8")

    assert _imported_modules(tmp_path / "tests/test_project.py") & NETWORK_MODULES == {"socket"}
    scanned = [p.relative_to(tmp_path).as_posix() for p in scanned_files(tmp_path)]
    assert scanned == [".ai-context/tools/planted/tool.py", "tests/test_managed.py"], scanned
    hits = {rel: _imported_modules(tmp_path / rel) & NETWORK_MODULES for rel in scanned}
    assert hits == {".ai-context/tools/planted/tool.py": {"socket"},
                    "tests/test_managed.py": {"requests"}}, hits


@pytest.mark.parametrize("source, expected", [
    ("import socket\n", "socket"),
    ("import urllib.request\n", "urllib.request"),
    ("from urllib.request import urlopen\n", "urllib.request"),
    ("from http import client\n", "http.client"),
])
def test_each_import_form_binds_the_network_name(tmp_path, source, expected):
    """Breaks if the walk stops seeing one import form: every file written that way then passes
    the scan, as it would if the walk returned an empty set."""
    path = tmp_path / "planted.py"
    path.write_text(source, encoding="utf-8")
    assert _imported_modules(path) & NETWORK_MODULES == {expected}
