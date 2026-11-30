"""Guard against control characters in tracked text files.

Windows paths written through tooling that interprets backslash escapes turn
`tools\validate.py` into `tools<VT>alidate.py`. It renders as a
line break, reads as a typo, and has shipped in this repo three times.

What is scanned: the files git tracks, plus the untracked files git does not
ignore, whose suffix is in `TEXT_SUFFIXES`. The list comes from
`git ls-files --cached --others --exclude-standard`, so the ignore rules are
the repository's own `.gitignore`, and git never enters an ignored folder:
nothing under `tasks/` is read, however much it holds.

Three loud failures, each with its own message so that none masks another:
git exits non-zero (no repository, or a fault); git exits 0 but writes to
stderr (a folder it could not open, whose files would otherwise go unscanned);
or the filtered list is empty (an exported copy inside another repository's
ignored folder, where git answers from the outer repository and lists nothing).
An empty parametrisation would pass as "1 skipped", so it is refused instead.
An exported copy of this repository therefore needs `git init` run in it
before its suite will collect.

Limits: an untracked file that a user's global excludes or
`.git/info/exclude` ignores is not scanned, though a tracked file always is.
And `GIT_` variables in the suite's environment redirect the listing to
another repository; nothing here clears them.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".md", ".py", ".ps1", ".yaml", ".yml", ".html", ".txt", ".ini"}

# Everything below 0x20 except tab, newline, carriage return.
FORBIDDEN = {c for c in range(0x20)} - {0x09, 0x0A, 0x0D}


def tracked_text_files(root: Path = REPO) -> list[Path]:
    # -z: names come NUL-separated and unquoted, so a non-ASCII name survives.
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z",
         "--cached", "--others", "--exclude-standard"],
        capture_output=True,
    )
    stderr = result.stderr.decode("utf-8", errors="replace").strip()
    if result.returncode != 0:
        raise RuntimeError(
            f"git ls-files exited {result.returncode} in {root}: {stderr}")
    if stderr:
        raise RuntimeError(
            f"git ls-files reported a problem in {root}: {stderr}")
    names = result.stdout.decode("utf-8").split("\x00")
    found = sorted(
        root / name for name in names
        if name
        and Path(name).suffix.lower() in TEXT_SUFFIXES
        and (root / name).is_file()
    )
    if not found:
        raise RuntimeError(
            f"git listed no text file in {root}. If this is an exported copy, "
            "run `git init` in it first.")
    return found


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


@pytest.fixture
def git_env(monkeypatch, tmp_path_factory):
    """Hold the child git to defaults: no `GIT_` name from the host, no user or
    system config (so `core.quotepath` and `core.excludesFile` cannot change the
    listing), and no per-user folder with an ignore file."""
    import os

    for name in [n for n in os.environ if n.startswith("GIT_")]:
        monkeypatch.delenv(name)
    config = tmp_path_factory.mktemp("gitconfig") / "empty.gitconfig"
    config.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("xdg")))


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True,
                   capture_output=True)


def test_the_listing_is_tracked_and_unignored_text_files(git_env, tmp_path):
    """Breaks if the listing loses tracked files (`--cached`), untracked ones
    (`--others`), the ignore rules (`--exclude-standard`), the suffix filter, its
    lower-casing, the `is_file()` filter or `-z`: a control character in an
    ignored folder would then fail the suite, or a real file would go unscanned."""
    _git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_text("tasks/\nscratch/\nkept/\n",
                                         encoding="utf-8")
    for name in ("a.md", "café.md", "UPPER.MD", "b.json"):
        (tmp_path / name).write_text("text\n", encoding="utf-8")
    for folder in ("tasks", "scratch", "kept"):
        (tmp_path / folder).mkdir()
    (tmp_path / "tasks" / "x.md").write_text("\x0b", encoding="utf-8")
    (tmp_path / "scratch" / "y.md").write_text("\x0b", encoding="utf-8")
    (tmp_path / "kept" / "forced.md").write_text("text\n", encoding="utf-8")
    _git(tmp_path, "add", "-f", "kept/forced.md")
    (tmp_path / "gone.md").write_text("text\n", encoding="utf-8")
    _git(tmp_path, "add", "gone.md")
    (tmp_path / "gone.md").unlink()

    listed = tracked_text_files(tmp_path)

    assert {p.relative_to(tmp_path).as_posix() for p in listed} == {
        "a.md", "café.md", "UPPER.MD", "kept/forced.md"}
    assert listed == sorted(listed)


def test_the_listing_fails_outside_a_repository(git_env, monkeypatch, tmp_path):
    """Breaks if a missing repository yields an empty or partial list instead of
    a raise that names git's exit code."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    bare = tmp_path / "norepo"
    bare.mkdir()
    (bare / "a.md").write_text("text\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="git ls-files exited"):
        tracked_text_files(bare)


def test_the_listing_fails_where_git_lists_nothing(git_env, tmp_path):
    """Breaks if an export under an ignored folder parametrises over nothing and
    passes as "1 skipped" (measured: exit 0): git answers from the outer
    repository and lists nothing, without an error."""
    _git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_text("inner/\n", encoding="utf-8")
    inner = tmp_path / "inner"
    inner.mkdir()
    (inner / "a.md").write_text("text\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="git listed no text file"):
        tracked_text_files(inner)


def test_the_listing_fails_when_git_reports_a_problem(git_env, monkeypatch,
                                                      tmp_path):
    """Breaks if git's warning about a folder it could not open is ignored: that
    part of the tree would go unscanned while the suite passed. Git exits 0 with
    the warning on stderr, so a fake stands in for a deny-read folder, which is
    Windows-ACL-specific."""
    (tmp_path / "a.md").write_text("text\n", encoding="utf-8")

    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(
            args, 0, stdout=b"a.md\x00",
            stderr=b"warning: could not open directory 'x/': Permission denied\n")

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match="git ls-files reported a problem"):
        tracked_text_files(tmp_path)


def test_the_scan_is_parametrised_over_the_listing():
    """Breaks if the decorator is fed a list other than the listing, such as the
    old walk or a glob: the guard would then read files git does not name, or
    skip ones it does."""
    marks = [m for m in test_no_control_characters.pytestmark
             if m.name == "parametrize"]
    assert len(marks) == 1, marks
    scanned = list(marks[0].args[1])
    assert scanned == tracked_text_files(REPO), scanned
    assert Path(__file__).resolve() in scanned, scanned
