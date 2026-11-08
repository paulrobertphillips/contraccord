"""The git deny entries in .claude/settings.json stay configured.

What this guards: six entries in permissions.deny refuse the plain forms of
three git commands (stage-all with -A, stash, push) in every Claude session on
this repository. They are a second layer under the written bans in the agent
definitions, which stay. The owner pushes only from their own terminal, so the
push deny bars any push from inside a Claude session, the owner's included.

What was measured (2026-10-30, VS Code extension, on Windows, auto mode, the
main session and a general-purpose subagent): the three plain commands, their
argument forms and `cd . && git add -A` were refused.

What the deny does not catch: `git add --all`, `git add .`, `git add -u` and
`bash -c "git add -A"` ran past it, and `git -C . add -A` ran past it in a
subagent. Whether it catches `git -C . add -A` in the main session or
`git -C . push` anywhere was not seen (auto mode's own classifier refused them
first). A session under a named agent definition, and permission modes other
than auto, were not measured. This test is not a complete control.

Side effect: read-only subcommands under the same prefixes, such as
`git stash list` and `git push --dry-run`, are refused too.

How it is read: each entry is matched by list equality, never as a prefix or
substring. An equivalent spelling such as `Bash(git push:*)` counts as absent
(documented as equal, not measured: fail-closed). Anything added passes.

What it does not see: user and local settings (the same limit
tests/test_subagent_freshness.py documents), and whether the deny fires. It
proves the entries are configured, not that Claude Code honours them.
"""

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_REL = ".claude/settings.json"
ENTRIES = (
    "Bash(git add -A)",
    "Bash(git add -A *)",
    "Bash(git stash)",
    "Bash(git stash *)",
    "Bash(git push)",
    "Bash(git push *)",
)
IDS = ("add-A", "add-A-args", "stash", "stash-args", "push", "push-args")


def deny_errors(settings: dict) -> list[str]:
    permissions = settings.get("permissions")
    if not isinstance(permissions, dict):
        return [f"settings has no 'permissions' object; found: {permissions!r}"]
    deny = permissions.get("deny")
    if not isinstance(deny, list):
        return [f"permissions has no 'deny' list; found: {deny!r}"]
    return [
        f"permissions.deny does not hold {entry!r}; deny found: {deny!r}"
        for entry in ENTRIES
        if entry not in deny
    ]


def test_real_settings_deny_the_measured_git_forms():
    """Breaks if this fails: an entry was deleted or reworded, and that plain
    form runs again in a session."""
    settings = json.loads((REPO_ROOT / SETTINGS_REL).read_text(encoding="utf-8"))
    errors = deny_errors(settings)
    assert errors == []


def test_entries_beside_other_entries_are_accepted():
    """Breaks if this fails: the check became equality or order-sensitive, and
    the real file (which holds SendMessage, and will hold whatever a later
    slice adds) fails."""
    deny = ["SendMessage", *reversed(ENTRIES), "Foo"]
    assert deny_errors({"permissions": {"deny": deny}}) == []


@pytest.mark.parametrize("gone", ENTRIES, ids=IDS)
def test_each_entry_is_required_on_its_own(gone):
    """Breaks if this fails: one entry of a pair stands in for the other, or
    one survivor hides another's removal. Both halves of each pair are
    required because the measurement did not separate which of the pair refused a command,
    and whether the argument form matches the bare command is read, not
    measured."""
    deny = ["SendMessage", *[e for e in ENTRIES if e != gone]]
    assert deny_errors({"permissions": {"deny": deny}}) == [
        f"permissions.deny does not hold {gone!r}; deny found: {deny!r}"
    ]


@pytest.mark.parametrize(
    "gone, narrowed",
    [
        ("Bash(git add -A)", "Bash(git add -A docs)"),
        ("Bash(git push *)", "Bash(git push origin *)"),
    ],
    ids=["exact-narrowed", "args-narrowed"],
)
def test_narrowed_entry_does_not_count(gone, narrowed):
    """Breaks if this fails: membership became a prefix match, and a rule that
    denies one argument passes while every other form runs."""
    deny = ["SendMessage", *[narrowed if e == gone else e for e in ENTRIES]]
    assert deny_errors({"permissions": {"deny": deny}}) == [
        f"permissions.deny does not hold {gone!r}; deny found: {deny!r}"
    ]


def test_non_list_deny_is_reported():
    """Breaks if this fails: a string deny reaches the membership test, where
    `in` is a substring test, so the entries joined as one string pass."""
    for deny in (" ".join(["SendMessage", *ENTRIES]), {e: True for e in ENTRIES}):
        assert deny_errors({"permissions": {"deny": deny}}) == [
            f"permissions has no 'deny' list; found: {deny!r}"
        ]


def test_missing_permissions_or_deny_is_reported():
    """Breaks if this fails: deleting the key raises a traceback instead of
    naming what is missing, or only the first missing entry is reported."""
    assert deny_errors({}) == ["settings has no 'permissions' object; found: None"]
    assert deny_errors({"permissions": {"allow": []}}) == [
        "permissions has no 'deny' list; found: None"
    ]
    assert deny_errors({"permissions": {"deny": []}}) == [
        f"permissions.deny does not hold {entry!r}; deny found: []"
        for entry in ENTRIES
    ]
