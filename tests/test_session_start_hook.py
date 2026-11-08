"""SessionStart hook: prints the session id into context, and only a real one.

Hook input is outside our control and whatever the script prints lands in the
model's context. Each test pins one clause of the filter.
"""
from __future__ import annotations

import importlib.util
import json
import platform
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parent.parent
          / ".ai-context" / "tools" / "session-start" / "session_start.py")
UUID = "0123abcd-4567-89ef-0123-456789abcdef"
UNAVAILABLE = "Session id: UNAVAILABLE (hook input carried no session id)   Host: HOSTX\n"


@pytest.fixture
def hook(monkeypatch):
    spec = importlib.util.spec_from_file_location("session_start", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(platform, "node", lambda: "HOSTX")
    return mod


def _run(hook, capsys, raw: bytes) -> str:
    rc = hook.main(raw=raw)
    assert rc == 0
    return capsys.readouterr().out


def _payload(value) -> bytes:
    return json.dumps({"session_id": value}).encode()


def test_valid_id_is_printed(hook, capsys):
    """Breaks if the strategist is never handed its id, so session log lines cannot be written."""
    out = _run(hook, capsys, _payload(UUID))
    assert out == f"Session id: {UUID}   Host: HOSTX\n"


def test_missing_key_is_unavailable(hook, capsys):
    """Breaks if an object without session_id prints something other than UNAVAILABLE."""
    assert _run(hook, capsys, b'{"other": 1}') == UNAVAILABLE


def test_malformed_json_is_unavailable_and_not_echoed(hook, capsys):
    """Breaks if garbage stdin crashes the hook or is echoed into context."""
    out = _run(hook, capsys, b"not json CANARY-7f3a")
    assert "CANARY" not in out
    assert out == UNAVAILABLE


def test_invalid_utf8_is_unavailable(hook, capsys):
    """Breaks if undecodable stdin raises UnicodeDecodeError, erroring the hook at session start."""
    assert _run(hook, capsys, b"\xff") == UNAVAILABLE


def test_non_object_json_is_unavailable(hook, capsys):
    """Breaks if valid JSON that is not an object crashes on .get()."""
    assert _run(hook, capsys, b"[1, 2]") == UNAVAILABLE


def test_non_string_id_is_unavailable(hook, capsys):
    """Breaks if a non-string id reaches the regex and raises TypeError."""
    assert _run(hook, capsys, _payload(12345)) == UNAVAILABLE


def test_non_uuid_id_is_not_echoed(hook, capsys):
    """Breaks if arbitrary text from hook input is injected into context."""
    out = _run(hook, capsys, _payload("CANARY not a uuid"))
    assert "CANARY" not in out
    assert out == UNAVAILABLE


def test_uuid_prefixed_value_is_not_echoed(hook, capsys):
    """Breaks if the UUID check is unanchored, letting trailing text ride along."""
    out = _run(hook, capsys, _payload(UUID + " CANARY"))
    assert "CANARY" not in out
    assert out == UNAVAILABLE
