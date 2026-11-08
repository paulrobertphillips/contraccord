"""Every subagent deployment is a fresh agent, enforced by the harness.

`SendMessage` is the only way to continue a finished subagent; the `Agent` tool
has no resume parameter, so with `SendMessage` denied every deployment starts a
new agent. Without this test the deny line can be edited out of
`.claude/settings.json` and nothing notices: a resumed subagent carries its
whole prior context into every call, and the reviewer, the agent most often
re-invoked, is already the top cost line in the cost summaries.

The rule must be the bare tool name. `SendMessage(x)` is a narrowed rule that
denies only calls matching `x`, so it would leave every other call allowed and
look like a control while being none.

What this does not see: **user and local settings are outside the check.** An
allow rule in `~/.claude/settings.json` or `.claude/settings.local.json`, or a
session started with permissions bypassed, may defeat the deny (unverified);
either way it is outside this check. Same limit `tests/test_approved_tools.py`
documents for its own check.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_REL = ".claude/settings.json"
TOOL = "SendMessage"


def freshness_errors(settings: dict) -> list[str]:
    """Pure over a parsed settings dict, so synthetic inputs exercise every clause."""
    permissions = settings.get("permissions")
    if not isinstance(permissions, dict):
        return ["settings has no 'permissions' object"]
    deny = permissions.get("deny")
    if not isinstance(deny, list):
        return ["permissions has no 'deny' list"]
    if TOOL not in deny:
        return [f"permissions.deny does not hold the bare entry {TOOL!r}: {deny!r}"]
    return []


def test_real_settings_deny_send_message():
    """Breaks if this fails: subagents can be resumed again, and every resumed
    call re-sends the agent's whole prior context."""
    settings = json.loads((REPO_ROOT / SETTINGS_REL).read_text(encoding="utf-8"))
    errors = freshness_errors(settings)
    assert not errors, errors


def test_bare_entry_is_accepted():
    """Breaks if this fails: the validator rejects the correct line and the real
    settings file can never pass."""
    assert freshness_errors({"permissions": {"deny": [TOOL]}}) == []


def test_absent_entry_is_rejected():
    """Breaks if this fails: a deny list that omits the tool passes."""
    assert freshness_errors({"permissions": {"deny": ["WebFetch"]}}) != []


def test_narrowed_entry_is_rejected():
    """Breaks if this fails: `SendMessage(x)` passes, a rule that denies only
    some calls and so does not make every deployment fresh."""
    assert freshness_errors({"permissions": {"deny": [f"{TOOL}(x)"]}}) != []


def test_bare_entry_beside_other_entries_is_accepted():
    """Breaks if this fails: the check became equality, so the day a second deny
    entry is added the real settings file fails despite denying SendMessage."""
    assert freshness_errors({"permissions": {"deny": ["Foo", TOOL]}}) == []


def test_non_list_deny_is_rejected_and_names_deny():
    """Breaks if this fails: a string `deny` reaches `TOOL in deny`, where `in` is
    a substring test, so "SendMessage" as a bare string would pass."""
    for deny in (TOOL, {TOOL: True}):
        errors = freshness_errors({"permissions": {"deny": deny}})
        assert errors and "deny" in errors[0]


def test_missing_deny_or_permissions_fails_as_assertion_not_keyerror():
    """Breaks if this fails: deleting the key surfaces as a KeyError traceback
    instead of a message saying what is missing."""
    for settings in ({"permissions": {"allow": []}}, {}):
        errors = freshness_errors(settings)
        assert errors and all(isinstance(e, str) and e for e in errors)
    assert "deny" in freshness_errors({"permissions": {"allow": []}})[0]
    assert "permissions" in freshness_errors({})[0]
