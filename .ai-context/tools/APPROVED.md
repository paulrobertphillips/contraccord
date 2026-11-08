# Approved tools for the architecture-strategist

**Default-deny.** This is the complete list of commands the architecture-strategist may run. A
command not on it is not approved, however harmless it looks. Zero rows is a valid state, and it was
the state this file was created in.

**Protected surface.** No agent adds, edits or removes a row. Every row is the owner's, dated, and
approves **one command with one behaviour**: a tool whose behaviour changes needs a new approval
before it is run again, even if the command text is unchanged. The test beside it keeps each row's
allow rule identical to an entry in `.claude/settings.json` `permissions.allow`.

**Read by the architecture-strategist**, whose definition cites this file. Running a listed command
confers no right to edit it or anything under `.ai-context/tools/`; changes to a tool go coder →
reviewer, then back to the owner.

**The SessionStart id printer is not a row.** The harness runs it at session start, not the
architecture-strategist, so no allow rule applies to it and no approval here would govern it.

| tool | command | allow rule | reads | writes | approved |
|:--|:--|:--|:--|:--|:--|

## Worked examples, not approved

These two rows show the form for the two tools that ship with the system. Neither is approved, and
the test reads only the table above. To make one live, the owner copies its row into the table
above, writes `<approver>, YYYY-MM-DD` in its last cell, with the approver from
`.ai-context/project.json`, and adds its allow rule to `permissions.allow` in `.claude/settings.json`.

| tool | command | allow rule | reads | writes | approved |
|:--|:--|:--|:--|:--|:--|
| cost_summary.py | `.venv/Scripts/python.exe .ai-context/tools/cost-summary/cost_summary.py summary tasks/<topic>` | `Bash(.venv/Scripts/python.exe .ai-context/tools/cost-summary/cost_summary.py summary tasks/*)` | `tasks/<topic>/_ai_session_id.log`; for each session in it, `~/.claude/projects/*/<sid>.jsonl` and `~/.claude/projects/*/<sid>/subagents/`; `rates.json` | `tasks/<topic>/cost-summary.md`, replaced on each run; nothing else | |
| run_suite.py | `.venv/Scripts/python.exe .ai-context/tools/run-suite/run_suite.py` | `Bash(.venv/Scripts/python.exe .ai-context/tools/run-suite/run_suite.py)` | the repository, as the tests under `tests/` read it | pytest's caches only: `.pytest_cache/`, `__pycache__/` folders, and pytest's temporary folders under the system temp directory; nothing tracked | |
