"""Run the whole test suite exactly as a plain `python -m pytest` does, and nothing else.

Why a wrapper: the approved-tools list admits only commands that start a script under
`.ai-context/tools/`, so a plain pytest row cannot be listed. This script is that row.

Why each clause exists:
- It refuses every argument, including an empty string. An argument could narrow the run
  (`-k`) or quiet it (`-q`), and the count it prints would then pass for the whole suite. The
  refusal never echoes the argument, so caller text cannot reach the reader's context. Exit 64 sits
  outside pytest's exit codes 0 to 5, so a refusal never reads as a pytest outcome.
- It adds no `-q` and no path. `pytest.ini` already sets `-q`, and a second one suppresses the
  `N passed` summary line. `testpaths` supplies the directory.
- Stdin is closed: nothing in a run may wait on a keyboard.
- Output is not captured, so pytest's own summary line is what the caller sees.
- pytest's exit code is returned unchanged.

No try/except: a failure to start the interpreter surfaces as a traceback, and an unexpected case
fails loudly. Stdlib only; makes no network call.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
COMMAND = [sys.executable, "-m", "pytest"]
REFUSAL = "run_suite.py takes no arguments; it runs the whole suite as approved."
REFUSED = 64


def main(argv: list[str]) -> int:
    if argv:
        sys.stderr.write(REFUSAL + "\n")
        return REFUSED
    return subprocess.run(COMMAND, cwd=REPO_ROOT, stdin=subprocess.DEVNULL).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
