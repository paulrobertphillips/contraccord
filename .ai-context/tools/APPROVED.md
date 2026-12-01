# Approved tools for the architecture-strategist

**Default-deny.** This is the complete list of commands the architecture-strategist may run. A
command not on it is not approved, however harmless it looks. Zero rows is a valid state, and it was
the state this file was created in.

**Protected surface.** No agent adds, edits or removes a row. Every row is the owner's, dated or
granted by install (below), and approves **one command with one behaviour**: a tool whose behaviour
changes needs a new approval before it is run again, even if the command text is unchanged. The test
beside it keeps each row's allow rule identical to an entry in `.claude/settings.json`
`permissions.allow`.

**Rows granted by install.** A row whose last cell is `granted by install` came with the template,
and running install was the owner's grant of it: install writes it with the project's interpreter
and adds its allow rule, and start-up writes the approver only afterwards. The test holds such a row
to the text the template ships, cell for cell, so writing the cell grants nothing, and a row whose
text changes needs the owner's name and a date like any other.

**Read by the architecture-strategist**, whose definition cites this file. Running a listed command
confers no right to edit it or anything under `.ai-context/tools/`; changes to a tool go coder →
reviewer, then back to the owner.

**The SessionStart id printer is not a row.** The harness runs it at session start, not the
architecture-strategist, so no allow rule applies to it and no approval here would govern it.

| tool | command | allow rule | reads | writes | approved |
|:--|:--|:--|:--|:--|:--|
| inventory.py | `.venv/Scripts/python.exe .ai-context/tools/start-up/inventory.py` | `Bash(.venv/Scripts/python.exe .ai-context/tools/start-up/inventory.py)` | the names and sizes of the folders and files under the project's root, and the text of each `.py` file, except under `.git` and virtual environments at any depth and the top-level `tasks/` and `.ai-context/` | nothing; it prints a JSON inventory | granted by install |
| write_settings.py | `.venv/Scripts/python.exe .ai-context/tools/start-up/write_settings.py` | `Bash(.venv/Scripts/python.exe .ai-context/tools/start-up/write_settings.py)` | `tasks/start-up-proposal.md`, `.ai-context/project.json`, `CLAUDE.md`, `.ai-context/SESSION.md`, whether `.ai-context/started` exists, and the folders the proposal names in `code_dirs` | nothing; it prints what `--approve` would write. The write form, `--approve`, is not approved here: the owner runs it | granted by install |
| run_suite.py | `.venv/Scripts/python.exe .ai-context/tools/run-suite/run_suite.py` | `Bash(.venv/Scripts/python.exe .ai-context/tools/run-suite/run_suite.py)` | what the project's tests read | what the project's tests write, and pytest's caches: `.pytest_cache/`, `__pycache__/` folders, and pytest's temporary folders under the system temp directory. The template's own tests write only those caches, nothing tracked | granted by install |
| cost_summary.py | `.venv/Scripts/python.exe .ai-context/tools/cost-summary/cost_summary.py summary tasks/<topic>` | `Bash(.venv/Scripts/python.exe .ai-context/tools/cost-summary/cost_summary.py summary tasks/*)` | `tasks/<topic>/_ai_session_id.log`; for each session in it, `~/.claude/projects/*/<sid>.jsonl` and `~/.claude/projects/*/<sid>/subagents/`; `rates.json` | `tasks/<topic>/cost-summary.md`, replaced on each run; nothing else | granted by install |
