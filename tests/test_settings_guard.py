"""The settings every session depends on stay configured.

Two things in `.claude/settings.json` make a session what this system assumes it
is, and until this test nothing read either of them:

- `"agent": "architecture-strategist"` runs the main session as the
  architecture-strategist (`.ai-context/README.md`, "The roster"). Without it
  the session does not run under that definition, so the role boundaries the
  owner relies on are not loaded.
- The `SessionStart` hook runs two commands. `cat .ai-context/SESSION.md` puts
  the session record into context, which is how a fresh session knows where the
  work stands without spending a tool call. The id printer,
  `.ai-context/tools/session-start/session_start.py`, gives the session its own
  id, which `.ai-context/routing.md` has it write into a plan's session log.
  Both must run on `startup`, `clear`, `compact` and `resume`: `compact` was added so that
  a compaction never silently loses the live agent ids, and `resume` so that a session
  reopened from history is shown the record as well.

How the hook is read. A command counts as running on a source when some
`SessionStart` group lists that source as one whole `|`-separated alternative of
its matcher and holds an entry of type `command` with exactly that text, so a
command with more appended to it does not count. The
matcher is split, never searched: `cleared` contains `clear` and does not cover
it. Each command is checked on its own, so one surviving command cannot stand in
for the other. The four sources are written out again in the test that requires
each one, so dropping a source from `SOURCES` turns that test red rather than
passing with one case fewer. Anything added passes: an extra command, group or hook event,
so a temporary probe hook set beside these cannot turn the suite red.

What this does not see. A matcher of `*`, an empty or omitted matcher, or a
regular expression other than plain `|`-separated names is reported as not
covering a source, although Claude Code may match it; the failure prints the
matcher it found. The `timeout` values are not checked. User and local settings
are outside the check, the same limit `tests/test_subagent_freshness.py`
documents. And it proves the entries are configured, not that the hook fires.

Where the interpreter comes from. The id printer is started by the interpreter in
`.ai-context/project.json`, read through the shared reader. `.claude/settings.json` cannot
read a variable, so its command is written out and held to the settings file here. The
synthetic tests use an invented interpreter, and this repository's settings are read only by
the tests that say so.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_REL = ".claude/settings.json"
PROJECT_REL = ".ai-context/project.json"
READER_PATH = REPO_ROOT / ".ai-context" / "tools" / "project-settings" / "project_settings.py"
AGENT = "architecture-strategist"
ID_PRINTER = ".ai-context/tools/session-start/session_start.py"
# Invented, so that no real project's interpreter equals it.
PLANTED_INTERPRETER = "planted/bin/python3"
# Written out, not built by commands(), so that it pins what commands() builds.
COMMANDS = (
    "cat .ai-context/SESSION.md",
    "planted/bin/python3 .ai-context/tools/session-start/session_start.py",
)
SOURCES = ("startup", "clear", "compact", "resume")


def _load_reader():
    spec = importlib.util.spec_from_file_location("test_settings_guard_project_settings", READER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


READER = _load_reader()


def commands(interpreter: str) -> tuple[str, str]:
    return ("cat .ai-context/SESSION.md", f"{interpreter} {ID_PRINTER}")


def session_start_entries(settings: dict) -> list[tuple[list[str], object, object]]:
    """(matcher alternatives, type, command) of every SessionStart entry. Raises
    AttributeError or TypeError on a shape it cannot read, never guesses one."""
    found = []
    for group in settings.get("hooks", {}).get("SessionStart", []):
        alternatives = group.get("matcher", "").split("|")
        for entry in group.get("hooks", []):
            found.append((alternatives, entry.get("type"), entry.get("command")))
    return found


def wiring_errors(settings: dict, interpreter: str) -> list[str]:
    """Pure over a parsed settings dict, so synthetic inputs exercise every clause.
    Each error says what was found, not only what is missing."""
    errors = []
    if "agent" not in settings:
        errors.append(f"settings has no 'agent' key; top-level keys found: {sorted(settings)!r}")
    elif settings["agent"] != AGENT:
        errors.append(f"agent is {settings['agent']!r}, not {AGENT!r}")
    try:
        found = session_start_entries(settings)
    except (AttributeError, TypeError) as exc:
        errors.append(
            f"hooks.SessionStart could not be read ({type(exc).__name__}: {exc}); "
            f"hooks found: {settings.get('hooks')!r}"
        )
        return errors
    missing = [
        f"SessionStart command {command!r} does not run on {source!r}"
        for command in commands(interpreter)
        for source in SOURCES
        if not any(
            source in alternatives and kind == "command" and text == command
            for alternatives, kind, text in found
        )
    ]
    if missing:
        missing.append(
            "SessionStart entries found (matcher alternatives, type, command): " + repr(found)
        )
    return errors + missing


def _good() -> dict:
    return {
        "agent": AGENT,
        "hooks": {"SessionStart": [{
            # Written out, not "|".join(SOURCES): a source added to the constant must not
            # change the fixture with it.
            "matcher": "startup|clear|compact|resume",
            "hooks": [{"type": "command", "command": c, "timeout": 5} for c in COMMANDS],
        }]},
    }


def _not_run(command: str, sources=SOURCES) -> list[str]:
    return [f"SessionStart command {command!r} does not run on {s!r}" for s in sources]


def test_real_settings_keep_agent_and_session_start_hook():
    """Breaks if this fails: `.claude/settings.json` lost the strategist identity,
    or a session starts without SESSION.md or its own id in context on startup,
    clear, compact or resume, or the id printer is started by an interpreter other than the project
    settings name. The errors name what is missing and what was found. Reads this
    repository's own settings and `.claude/settings.json` deliberately."""
    settings = json.loads((REPO_ROOT / SETTINGS_REL).read_text(encoding="utf-8"))
    interpreter = READER.load(REPO_ROOT / PROJECT_REL).interpreter
    errors = wiring_errors(settings, interpreter)
    assert not errors, errors


def test_another_interpreter_turns_the_real_settings_red(tmp_path):
    """Breaks if this fails: the id-printer check holds the real file to a written-in
    interpreter, or accepts this repository's command beside the project's, so a project that
    starts Python another way gets a green test over a hook that does not run. Reads
    `.claude/settings.json` deliberately; the planted settings name an invented interpreter."""
    real = json.loads((REPO_ROOT / SETTINGS_REL).read_text(encoding="utf-8"))
    planted = tmp_path / "project.json"
    planted.write_text(json.dumps({
        "code_dirs": ["src"],
        "interpreter": PLANTED_INTERPRETER,
        "approver": "Owner",
        "invariants_heading": "## Rules",
        "strategist_documents": ["notes/"],
    }), encoding="utf-8")
    assert wiring_errors(real, READER.load(planted).interpreter) == _not_run(COMMANDS[1]) + [
        "SessionStart entries found (matcher alternatives, type, command): "
        + repr(session_start_entries(real))
    ]


def test_correct_wiring_is_accepted():
    """Breaks if this fails: the validator rejects the correct settings, and the
    real file can never pass."""
    assert wiring_errors(_good(), PLANTED_INTERPRETER) == []


def test_missing_agent_is_reported():
    """Breaks if this fails: deleting the `agent` line passes, and the main
    session silently stops being the architecture-strategist."""
    settings = _good()
    del settings["agent"]
    assert wiring_errors(settings, PLANTED_INTERPRETER) == [
        "settings has no 'agent' key; top-level keys found: ['hooks']"
    ]


def test_other_agent_is_reported():
    """Breaks if this fails: the check is presence only, so `agent` naming some
    other definition passes and the session runs as that one."""
    settings = _good()
    settings["agent"] = "architect"
    assert wiring_errors(settings, PLANTED_INTERPRETER) == ["agent is 'architect', not 'architecture-strategist'"]


@pytest.mark.parametrize("gone", COMMANDS, ids=["cat-session", "id-printer"])
def test_each_command_is_required_on_its_own(gone):
    """Breaks if this fails: the check passes when either command is present, so
    one survivor hides the other's removal."""
    settings = _good()
    group = settings["hooks"]["SessionStart"][0]
    group["hooks"] = [e for e in group["hooks"] if e["command"] != gone]
    errors = wiring_errors(settings, PLANTED_INTERPRETER)
    assert errors[:-1] == _not_run(gone)
    assert errors[-1].startswith("SessionStart entries found")


@pytest.mark.parametrize("field, value", [
    ("command", "head .ai-context/SESSION.md"),
    ("type", "prompt"),
    ("command", "cat .ai-context/SESSION.md; false"),
], ids=["other-command", "other-type", "appended-text"])
def test_entry_that_is_not_the_command_is_reported(field, value):
    """Breaks if this fails: an entry in the right place passes without being the
    right command, so a hook that no longer runs `cat` on SESSION.md, is no
    longer a command at all, or runs something more after it, still reads as
    configured. The appended-text case tells exact text from a prefix match."""
    settings = _good()
    settings["hooks"]["SessionStart"][0]["hooks"][0][field] = value
    errors = wiring_errors(settings, PLANTED_INTERPRETER)
    assert errors[:-1] == _not_run(COMMANDS[0])
    assert errors[-1].startswith("SessionStart entries found")


@pytest.mark.parametrize("source", SOURCES)
def test_matcher_is_split_not_searched(source):
    """Breaks if this fails: the matcher is matched as a substring, so a matcher
    whose alternative still contains the word (`cleared` for `clear`) passes
    although the hook no longer runs on that source."""
    settings = _good()
    settings["hooks"]["SessionStart"][0]["matcher"] = "|".join(
        s + "ed" if s == source else s for s in SOURCES
    )
    errors = wiring_errors(settings, PLANTED_INTERPRETER)
    assert errors[:-1] == _not_run(COMMANDS[0], (source,)) + _not_run(COMMANDS[1], (source,))
    assert errors[-1].startswith("SessionStart entries found")


@pytest.mark.parametrize("source", ["startup", "clear", "compact", "resume"])
def test_each_source_is_required(source):
    """Breaks if this fails: a session started that way (for `resume`, one reopened
    from history) opens without SESSION.md and its id, and nothing turns red. The
    sources are written out here, not read from `SOURCES`, so shrinking `SOURCES`
    fails a case instead of removing it."""
    settings = _good()
    matcher = settings["hooks"]["SessionStart"][0]["matcher"]
    settings["hooks"]["SessionStart"][0]["matcher"] = "|".join(
        s for s in matcher.split("|") if s != source
    )
    errors = wiring_errors(settings, PLANTED_INTERPRETER)
    assert errors[:-1] == _not_run(COMMANDS[0], (source,)) + _not_run(COMMANDS[1], (source,))
    assert errors[-1].startswith("SessionStart entries found")


def test_added_hooks_pass():
    """Breaks if this fails: the check became equality on the hook list, so the
    day an extra command, group or hook event is added (the harness probe the
    owner sets for a measurement, say) the suite turns red although nothing this
    system relies on was removed."""
    settings = _good()
    probe = {"type": "command", "command": "python probe.py", "timeout": 5}
    session_start = settings["hooks"]["SessionStart"]
    session_start[0]["hooks"].reverse()
    session_start[0]["hooks"].append(probe)
    session_start.append({"matcher": "startup", "hooks": [probe]})
    settings["hooks"]["PreToolUse"] = [{"matcher": "Bash", "hooks": [probe]}]
    assert wiring_errors(settings, PLANTED_INTERPRETER) == []


def test_unreadable_shape_is_reported_not_raised():
    """Breaks if this fails: a hand edit that leaves the hook in the wrong shape
    surfaces as a traceback instead of a message naming SessionStart and what was
    found there."""
    for hooks in (
        ["SessionStart"],
        {"SessionStart": "cat"},
        {"SessionStart": None},
        {"SessionStart": [{"matcher": ["startup"], "hooks": []}]},
        {"SessionStart": [{"matcher": "startup|clear|compact", "hooks": "cat"}]},
    ):
        errors = wiring_errors({"agent": AGENT, "hooks": hooks}, PLANTED_INTERPRETER)
        assert len(errors) == 1, (hooks, errors)
        assert errors[0].startswith("hooks.SessionStart could not be read"), (hooks, errors)
