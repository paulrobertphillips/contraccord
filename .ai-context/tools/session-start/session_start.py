"""Print the session id into context at SessionStart.

The architecture-strategist needs its own session id in context to append the
topic log line, and nothing else hands it over. The harness runs this
script, not the architecture-strategist, so it is not an approved-tools entry.

Only a UUID-shaped value is ever echoed: hook input is outside our control, and
anything that lands in context unfiltered is an injection path. Anything else
prints UNAVAILABLE. There is deliberately no catch-all except -- one would turn
a broken clause into a quiet UNAVAILABLE instead of a visible hook error.
"""
from __future__ import annotations

import json
import platform  # not socket: socket is on NETWORK_MODULES
import re
import sys

# Lowercase 8-4-4-4-12, measured from transcript filenames in ~/.claude/projects/.
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def main(raw: bytes | None = None) -> int:
    if raw is None:
        raw = sys.stdin.buffer.read()
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except json.JSONDecodeError:                                        # clause J
        data = None
    sid = data.get("session_id") if isinstance(data, dict) else None    # clause D
    host = platform.node()
    if isinstance(sid, str) and UUID_RE.fullmatch(sid):                 # clauses S, U
        print(f"Session id: {sid}   Host: {host}")
    else:
        print(f"Session id: UNAVAILABLE (hook input carried no session id)   Host: {host}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
