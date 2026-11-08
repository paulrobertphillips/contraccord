"""Guard against control characters in tracked text files.

Windows paths written through tooling that interprets backslash escapes turn
`tools\validate.py` into `tools<VT>alidate.py`. It renders as a
line break, reads as a typo, and has shipped in this repo three times.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".md", ".py", ".ps1", ".yaml", ".yml", ".html", ".txt", ".ini"}
SKIP_DIRS = {".git", ".venv", "data", "tasks", "__pycache__", ".pytest_cache"}

# Everything below 0x20 except tab, newline, carriage return.
FORBIDDEN = {c for c in range(0x20)} - {0x09, 0x0A, 0x0D}


def tracked_text_files() -> list[Path]:
    out = []
    for path in REPO.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if SKIP_DIRS & set(path.relative_to(REPO).parts):
            continue
        out.append(path)
    return sorted(out)


@pytest.mark.parametrize("path", tracked_text_files(), ids=lambda p: str(p.name))
def test_no_control_characters(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    found = [
        (i, hex(ord(ch)))
        for i, ch in enumerate(text)
        if ord(ch) in FORBIDDEN
    ]
    assert not found, (
        f"{path.relative_to(REPO)} contains control characters at {found[:5]} - "
        "almost certainly a mangled Windows path (backslash-v, backslash-f, ...)"
    )
