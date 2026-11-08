"""The suite runner the architecture-strategist may run.

Recursion bar: the runner starts the whole suite, so a test that reached the real `subprocess.run`
would run the suite inside the suite without end. Every test therefore goes through the `runner`
fixture, which replaces `subprocess.run` with a fake before the tool is called. Each test pins one
clause of the tool.
"""
from __future__ import annotations

import importlib.util
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / ".ai-context" / "tools" / "run-suite" / "run_suite.py"
REFUSAL = "run_suite.py takes no arguments; it runs the whole suite as approved.\n"


class Calls(list):
    rc = 0


@pytest.fixture
def runner(monkeypatch):
    calls = Calls()

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return subprocess.CompletedProcess(cmd, calls.rc)

    monkeypatch.setattr(subprocess, "run", fake_run)
    spec = importlib.util.spec_from_file_location("run_suite", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, calls


def test_no_argument_runs_the_fixed_command(runner):
    """Breaks if the runner adds -q (the count vanishes), runs from the wrong directory, leaves
    stdin open, or captures pytest's output instead of showing it."""
    mod, calls = runner
    assert mod.main([]) == 0
    assert calls == [([sys.executable, "-m", "pytest"],
                      {"cwd": REPO, "stdin": subprocess.DEVNULL})]


@pytest.mark.parametrize("rc", [1, 2, 5])
def test_exit_code_is_pytests(runner, rc):
    """Breaks if a failing suite reads as a pass, or as a different kind of failure."""
    mod, calls = runner
    calls.rc = rc
    assert mod.main([]) == rc


@pytest.mark.parametrize("argv", [["-q"], ["tests/test_x.py"], ["-k", "x"], [""]])
def test_any_argument_is_refused(runner, capsys, argv):
    """Breaks if an argument narrows or quiets the approved run, so a smaller 'passed' count
    reads as the whole suite. Single-argument and empty-string cases catch a too-loose predicate."""
    mod, calls = runner
    rc = mod.main(argv)
    assert calls == []
    assert rc == 64
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == REFUSAL


def test_refusal_does_not_echo_the_argument(runner, capsys):
    """Breaks if caller-supplied text is written back into the strategist's context."""
    mod, calls = runner
    mod.main(["CANARY-7f3a91"])
    out = capsys.readouterr()
    assert "CANARY-7f3a91" not in out.out
    assert "CANARY-7f3a91" not in out.err


def test_entry_point_drops_the_script_name(runner, monkeypatch):
    """Breaks if the script name is taken as an argument (every real invocation refused) or the
    exit code is lost on the way out."""
    mod, calls = runner
    calls.rc = 3
    monkeypatch.setattr(sys, "argv", [str(SCRIPT)])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert exc.value.code == 3
