"""Dev tools under .ai-context/tools/ and the template's tests under tests/ must not import a
network module.

The tools state that they make no network call, and the template promises that every one of its
tests runs offline. No other check reads either: a project's own boundary check, where it has one,
covers the project's code. A dev tool or a test that reached for socket or requests would otherwise
go unseen.

The module list and the import walk are this file's own, so the check runs with no project
test beside it. A project that keeps a list of its own keeps the two equal itself.

Two known limits. A test that reaches the network without importing a network module, such as a
subprocess call to curl, is not caught. And in a project that has installed the template, tests/
also holds the project's own tests, which this scan reads too: a project test that imports a
network module to mock a client fails here.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
DEV_TOOLS = sorted((REPO / ".ai-context" / "tools").rglob("*.py"))
TEST_FILES = sorted((REPO / "tests").glob("*.py"))
SCANNED = DEV_TOOLS + TEST_FILES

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
    assert DEV_TOOLS != [], DEV_TOOLS


@pytest.mark.parametrize("path", SCANNED, ids=lambda p: p.relative_to(REPO).as_posix())
def test_dev_tool_imports_no_network_module(path):
    """Breaks if a dev tool under .ai-context/tools/ or a test under tests/ imports a network
    module: the template's tools make no network call and its tests run offline."""
    hit = _imported_modules(path) & NETWORK_MODULES
    assert not hit, f"{path.relative_to(REPO)} imports network modules: {hit}"


def test_the_scan_includes_the_test_files():
    """Breaks if the argument values the scan test is actually parametrised over stop including
    this file and every file the tests/ glob finds: a decorator or a list built from the tools
    alone would then leave the test files unscanned, and their cases vanish silently. Reads the
    parametrize mark itself, not the constants that feed it, so no edit to either hides the loss."""
    marks = [m for m in test_dev_tool_imports_no_network_module.pytestmark
             if m.name == "parametrize"]
    assert len(marks) == 1, marks
    scanned = list(marks[0].args[1])
    assert Path(__file__).resolve() in scanned, scanned
    assert set(TEST_FILES) <= set(scanned), scanned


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
