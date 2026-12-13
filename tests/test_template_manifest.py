"""The template's manifest: what it lists, how it sorts files, what it marks protected.

Install and update both read `.ai-context/manifest.json` and the class lists in `template.py`.
A manifest that drifts from the files, a file in two classes, or a protected rule that quietly
moves each ends in an install that ships the wrong files or an update that overwrites a change
the owner should have approved. Every synthetic tree is built under `tmp_path`; nothing reads
the network, git or a subprocess.

This file belongs to the template repository only (its name starts `test_template_`, which the
not-shipped rule covers): in a project the real-tree tests would compare the project's whole tree
with an install record and fail on the first run.
"""
import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / ".ai-context" / "tools" / "template" / "template.py"
REGENERATE = ".ai-context/tools/template/template.py manifest"

_spec = importlib.util.spec_from_file_location("template_manifest_test_subject", SCRIPT)
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

# The plan's nine seeds, written out so a change to the script's list is seen against them.
PLAN_SEEDS = {
    "CLAUDE.md",
    ".ai-context/project.json",
    ".ai-context/SESSION.md",
    ".ai-context/principles/rules.md",
    ".ai-context/principles/log.md",
    ".ai-context/open-work.md",
    ".ai-context/ideas/log.md",
    ".ai-context/tools/APPROVED.md",
    "pytest.ini",
}
PLAN_MERGED = {".claude/settings.json", ".gitignore"}


def _write(root, rel, data=b"x\n"):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _sha(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


# ---- the real tree ----------------------------------------------------------


def test_the_manifest_matches_the_tree():
    """Editing a managed file without rebuilding the manifest leaves update comparing a project
    against checksums of files the template no longer holds; it must fail here, by name."""
    built = T.build_manifest(REPO)
    recorded = json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    if built == recorded:
        return
    built_files, recorded_files = built["files"], recorded["files"]
    missing = sorted(set(recorded_files) - set(built_files))
    extra = sorted(set(built_files) - set(recorded_files))
    changed = sorted(
        p for p in set(built_files) & set(recorded_files) if built_files[p] != recorded_files[p]
    )
    pytest.fail(
        f"the manifest is stale. Listed but not in the tree: {missing}. In the tree but not "
        f"listed: {extra}. Changed: {changed}. Version: built {built['version']!r}, recorded "
        f"{recorded['version']!r}. Rebuild with: python {REGENERATE}"
    )


def test_every_file_is_in_exactly_one_class():
    """A file in two classes is both copied and left alone: install and update would disagree
    about it. Each listed literal path must also exist, or a rename leaves a dead rule."""
    overlaps = {}
    for rel in T.walk(REPO):
        classes = T.classes_of(rel)
        if len(classes) > 1:
            overlaps[rel] = classes
    assert not overlaps, f"files in more than one class: {overlaps}"
    walked = set(T.walk(REPO))
    named = set(T.SEEDS) | set(T.MERGED) | set(T.NOT_SHIPPED_PATHS) | {T.RECORD}
    named.add(T.NOT_SHIPPED_FOLDER + "/template.py")
    absent = sorted(named - walked)
    assert not absent, f"class rules name files the tree does not hold: {absent}"


def test_the_classes_are_the_plans():
    """A class rule that moves (a seed made managed, a merged file made a seed) changes what
    install copies and update overwrites without any single file looking wrong."""
    walked = T.walk(REPO)
    seeds = {p for p in walked if "seed" in T.classes_of(p)}
    merged = {p for p in walked if "merged" in T.classes_of(p)}
    assert seeds == PLAN_SEEDS
    assert merged == PLAN_MERGED
    assert T.RECORD == ".ai-context/manifest.json"
    assert T.NOT_SHIPPED_PATHS == ("README.md", "LICENSE")
    assert T.NOT_SHIPPED_FOLDER == ".ai-context/tools/template"
    assert T.NOT_SHIPPED_TEST_PREFIX == "tests/test_template_"


def test_the_walk_skips_what_the_gitignore_lists(tmp_path):
    """The template's `.gitignore` is the only list of what the walk skips. If the walk lists a
    file a line of the real file covers, a cache, scratch or a user's settings reach the manifest
    and every project. `tasks/` must stay listed: it holds the plans and the session log, which
    must never ship. `.claude/settings.local.json` must stay listed: it is one person's own
    settings. Removing either turns this red, by name; every other line can come and go."""
    real = REPO / ".gitignore"
    patterns = [
        line.strip()
        for line in real.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert patterns
    assert "tasks/" in patterns
    assert ".claude/settings.local.json" in patterns
    for index, pattern in enumerate(patterns):
        root = tmp_path / str(index)
        _write(root, ".gitignore", real.read_bytes())
        body = pattern.rstrip("/")
        if "/" in body:
            _write(root, body if not pattern.endswith("/") else body + "/p.md")
        elif pattern.endswith("/"):
            _write(root, body + "/p.md")
            _write(root, "deep/" + body + "/p.md")
        else:
            _write(root, body)
            _write(root, "deep/" + body)
        _write(root, "kept.md")
        assert T.walk(root) == [".gitignore", "kept.md"], pattern


def test_the_walk_takes_its_skips_from_the_gitignore(tmp_path):
    """Breaks if the walk takes its skips from anything but the file (a hand-kept list, or one
    kept as well), or reads a form wrongly: a folder form skips a folder at any depth and never a
    file of that name, a name form skips a file or a folder at any depth, and a path form skips
    that path from the root only, and what is under it."""
    _write(
        tmp_path,
        ".gitignore",
        b"# a comment naming tasks/ and *.log\nplanted-dir/\nplanted-name\n"
        b"sub/planted-path.md\nsub/planted-folder/\n",
    )
    for rel in (
        "planted-dir/a.md",
        "x/planted-dir/b.md",
        "z/planted-dir",
        "planted-name",
        "q/planted-name/c.md",
        "sub/planted-path.md",
        "other/sub/planted-path.md",
        "sub/planted-folder/d.md",
        "tasks/t.md",
        "keep.md",
    ):
        _write(tmp_path, rel)
    assert T.walk(tmp_path) == [
        ".gitignore",
        "keep.md",
        "other/sub/planted-path.md",
        "tasks/t.md",
        "z/planted-dir",
    ]


@pytest.mark.parametrize("line", ["!keep.md", "*.log", "a?.md", "[ab].md", "/rooted/", "a\\#b"])
def test_the_walk_refuses_a_line_it_cannot_read(tmp_path, line):
    """Breaks if a line the walk cannot read (a negation, a wildcard, a leading slash, an
    escape) is read as something else: the walk would ship or skip files the owner meant the
    other way, and the manifest would describe another template."""
    _write(tmp_path, ".gitignore", ("tasks/\n" + line + "\n").encode("utf-8"))
    with pytest.raises(ValueError, match="cannot read the line") as err:
        T.walk(tmp_path)
    assert repr(line) in str(err.value)


@pytest.mark.parametrize("case", ["missing", "comments and blank lines only"])
def test_the_walk_refuses_a_gitignore_with_no_pattern(tmp_path, case):
    """Breaks if a missing or empty ignore list lets the walk ship every cache and scratch
    folder: the manifest would list them and every project would receive them."""
    if case == "missing":
        match = "is missing"
    else:
        _write(tmp_path, ".gitignore", b"# only a comment, with * and ! in it\n\n   \n")
        match = "lists no pattern"
    with pytest.raises(ValueError, match=match):
        T.walk(tmp_path)


def test_the_walk_refuses_a_nested_gitignore(tmp_path):
    """Breaks if a `.gitignore` below the root is silently disobeyed: the walk reads only the
    root's, so a nested one would hide nothing and its owner would think it did."""
    _write(tmp_path, ".gitignore", b"tasks/\n")
    _write(tmp_path, "docs/.gitignore", b"x\n")
    with pytest.raises(ValueError, match="reads only the root's"):
        T.walk(tmp_path)


def test_the_version_is_three_numbers():
    """Update compares versions; a malformed one, or one the manifest does not carry, makes the
    comparison meaningless."""
    assert re.fullmatch(r"\d+\.\d+\.\d+", T.VERSION)
    recorded = json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    assert recorded["version"] == T.VERSION


def test_the_version_is_this_release():
    """Breaks if the installer's version, or the manifest's copy of it, is anything but this
    release's 0.2.0. Every other check compares with `T.VERSION`, so setting both back to an
    older number would pass them all. Each release changes this literal with the value, on
    purpose: a version change is then made in two places a reviewer sees."""
    assert T.VERSION == "0.2.0"
    recorded = json.loads((REPO / T.RECORD).read_text(encoding="utf-8"))
    assert recorded["version"] == "0.2.0"


# ---- synthetic trees --------------------------------------------------------

PROTECTED_CASES = [
    (".claude/agents/coder.md", True),
    (".claude/agents/team/lead.md", True),
    (".claude/agents/notes.txt", False),
    (".claude/commands/checkpoint.md", False),
    (".ai-context/tools/strategist-edit-guard/strategist_edit_guard.py", True),
    (".ai-context/tools/strategist-edit-guard/data/x.json", True),
    (".ai-context/tools/run-suite/run_suite.py", False),
    ("tests/test_x.py", True),
    ("tests/fixtures/x.json", True),
    ("docs/tests/x.py", False),
    ("testsuite/x.py", False),
    ("README.md", False),
]


@pytest.mark.parametrize(
    "rel, expected", PROTECTED_CASES, ids=[rel for rel, _ in PROTECTED_CASES]
)
def test_is_protected(rel, expected):
    """Each protected rule (agent definitions, the edit guard, every test) must hold at any
    depth and only for its own folder: a missed path is replaced without the owner's approval,
    an extra one stops every update."""
    assert T.is_protected(rel) is expected


def test_crlf_and_lf_give_one_checksum(tmp_path):
    """A Windows checkout and another checkout of one commit must give one checksum, or the
    manifest test fails on whichever host did not build it."""
    crlf = _write(tmp_path, "crlf.txt", b"a\r\nb\r\n")
    lf = _write(tmp_path, "lf.txt", b"a\nb\n")
    other = _write(tmp_path, "other.txt", b"a\nc\n")
    assert T.file_sha256(crlf) == T.file_sha256(lf)
    assert T.file_sha256(other) != T.file_sha256(lf)


def test_the_walk_lists_exactly_the_shipped_tree(tmp_path):
    """The walk must skip git's folder, the ignored folders at any depth and the ignored paths,
    and nothing else; otherwise caches or a user's settings reach the manifest."""
    _write(tmp_path, ".gitignore", b"tasks/\n__pycache__/\n.claude/settings.local.json\n")
    for rel in (
        ".git/config",
        "tasks/x.md",
        "tests/__pycache__/x.pyc",
        ".claude/settings.local.json",
        "a.md",
        "tests/t.py",
    ):
        _write(tmp_path, rel)
    assert T.walk(tmp_path) == [".gitignore", "a.md", "tests/t.py"]


def test_the_manifest_lists_managed_files_only(tmp_path):
    """Seeds, merged, not shipped and the record must stay out of the manifest, and a managed
    file must carry its own checksum and protected flag."""
    data = {
        "CLAUDE.md": b"seed\n",
        ".gitignore": b"merged\n",
        "README.md": b"not shipped\n",
        ".ai-context/tools/template/template.py": b"not shipped\n",
        ".ai-context/manifest.json": b"{}\n",
        ".claude/agents/a.md": b"agent\r\n",
        "docs/page.html": b"<p>page</p>\n",
        "tests/test_y.py": b"def test_y(): pass\n",
    }
    for rel, content in data.items():
        _write(tmp_path, rel, content)
    manifest = T.build_manifest(tmp_path)
    assert manifest["version"] == T.VERSION
    assert manifest["files"] == {
        ".claude/agents/a.md": {"sha256": _sha(data[".claude/agents/a.md"]), "protected": True},
        "docs/page.html": {"sha256": _sha(data["docs/page.html"]), "protected": False},
        "tests/test_y.py": {"sha256": _sha(data["tests/test_y.py"]), "protected": True},
    }


def test_the_manifest_command_writes_the_manifest(tmp_path, capsys):
    """The command is how the record is made; if it builds but does not write, the committed
    manifest goes stale unnoticed."""
    _write(tmp_path, ".gitignore", b"tasks/\n")
    _write(tmp_path, "docs/page.html")
    (tmp_path / ".ai-context").mkdir()
    assert T.main(["manifest"], root=tmp_path) == 0
    text = (tmp_path / T.RECORD).read_bytes().decode("utf-8")
    assert json.loads(text) == T.build_manifest(tmp_path)
    assert text.endswith("\n")
    assert "1 managed files" in capsys.readouterr().out


def test_the_manifest_command_refuses_an_extra_argument(tmp_path):
    """An argument the command does not know must stop it before it writes: a mistyped flag
    must not rewrite a project's install record."""
    _write(tmp_path, "docs/page.html")
    (tmp_path / ".ai-context").mkdir()
    with pytest.raises(SystemExit) as stopped:
        T.main(["manifest", "x"], root=tmp_path)
    assert stopped.value.code not in (0, None)
    assert not (tmp_path / T.RECORD).exists()
