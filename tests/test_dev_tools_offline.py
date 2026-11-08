"""Dev tools under .ai-context/tools/ must not import a network module.

The tools state that they make no network call, and no other check reads this folder: a
project's own boundary check, where it has one, covers the project's code. A dev tool that
reached for socket or requests would otherwise go unseen.

The module list and the import walk are this file's own, so the check runs with no project
test beside it. A project that keeps a list of its own keeps the two equal itself.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
DEV_TOOLS = sorted((REPO / ".ai-context" / "tools").rglob("*.py"))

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


@pytest.mark.parametrize("path", DEV_TOOLS, ids=lambda p: p.name)
def test_dev_tool_imports_no_network_module(path):
    """Breaks if a dev tool imports a network module outside the classified boundary clients."""
    hit = _imported_modules(path) & NETWORK_MODULES
    assert not hit, f"{path.relative_to(REPO)} imports network modules: {hit}"
