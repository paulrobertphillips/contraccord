---
description: Set up a newly installed project - inventory it, interview the owner, write the proposal, show the settings writer's check, and walk the owner through the write; writes only the proposal
---

Set up a project the template was just installed in: list what it holds, ask the owner what that
leaves open, put the full proposal to him, show what the settings writer would change, and walk him
through running the write himself. It writes one file, the proposal.

Argument: `$ARGUMENTS`

## What to do

1. **Echo the argument.** The first line of the reply, after the identity marker, is
   `Argument received: "<the argument above>"`, verbatim, including when it is empty. `/start-up`
   takes no argument: a non-empty one is refused, and it stops.
2. **Refuse, naming the condition, and stop,** when any of these holds:
   - The marker `installed` in `.ai-context/` is absent: the template is not installed here.
   - The marker `started` in `.ai-context/` exists: start-up has already run. Deleting it is the
     owner's, by hand; the writer's own refusal says the same.
   - The inventory, the writer's check form or the suite runner is not on the approved-tools list,
     exactly as written there. Say which, and that the owner adds rows
     (`.ai-context/README.md`, "The protected surface"). A permission prompt for any of them is
     reported to the owner as a finding, not answered
     (`.claude/agents/architecture-strategist.md`, "Approved tools").
3. **Run the inventory** exactly as the approved-tools list writes it. Read its JSON.
4. **Read only these:** each file under `flagged` in the inventory; `.ai-context/project.json`;
   `CLAUDE.md`. Nothing else in the project. A flagged file longer than the Read tool's default is
   read to that default, and the proposal says so. Describing an entry point, cite the regex, not
   prose: a `.py` file with a line matching `^if\s+__name__\s*==\s*['"]__main__['"]\s*:`
   (`ENTRY_POINT_IDIOM` in `.ai-context/tools/start-up/inventory.py`), or a file named
   `__main__.py`.
5. **Interview the owner** for what the inventory and the read leave open, one question at a time.
   Name each value you propose as the owner's to approve, with its source: a file you read, an
   inventory fact, or his answer. The fixed rules:
   - **`interpreter`:** copied unchanged from the current `.ai-context/project.json`. Never proposed
     differently: the writer refuses a change, and the interpreter is set at install. If it is a
     path inside the project and the inventory shows no virtual environment there, say so and
     stop: the owner fixes it at install, not here. A command on the path or an absolute path is
     not checked here; step 11's suite run shows one that does not work.
   - **`approver`:** the name the owner gives. Before using it, check it against the writer's rule,
     the regex `[^\x00-\x20,|]+(?: [^\x00-\x20,|]+)*`: words of no space, comma, pipe or control
     character, joined by single spaces.
   - **`code_dirs`:** only folders the inventory lists as top-level folders. Show each candidate
     with the facts behind it: its extensions, `test_files` and `packages`. Never a folder that
     does not exist. Written without a trailing slash.
   - **`invariants_heading`:** always the seed's value, `## Invariants`. The writer replaces the
     region of the line that starts with that value, so an existing heading such as
     `## Invariants - do not relax` is matched. If `CLAUDE.md` keeps its invariants under another
     heading, tell the owner that the writer will add a `## Invariants` section and leave his own
     section as it is, for him to remove by hand.
   - **`strategist_documents`:** only files and folders that exist; none may lie under or contain a
     code folder, `.ai-context`, `.claude` or `tasks`. The writer refuses one that does.
   - **The "Project parameters" body:** the seed's ten bullets, each bold lead-in kept word for
     word, in the seed's order, because the rules cite them by name. Only the text after each
     lead-in changes. The code directories line lists exactly the `code_dirs` values, each as one
     backtick span with a trailing slash, and nothing else in backticks on that line.
   - **The code map bullet:** the rules count the code files an idea would touch from it and from
     file searches (`.ai-context/loop.md` loop step 2b), so it is proposed, never left at the
     seed's "none yet". One of two forms. The owner approves it at the proposal (step 8); no
     approval label is written into the `CLAUDE.md` line.
     - **A pointer,** when the owner names a document that maps the project's design to its code,
       or the `CLAUDE.md` bullet already points to one: that document's path in backticks, then a
       comma and its section's name in double quotes when there is one. Do not read it; step 7
       checks it. A pointer already in the bullet is kept.
     - **An existing inline map is kept as written,** when the `CLAUDE.md` bullet already holds one:
       show it to the owner, who may approve a change. The seed's "none yet", or any bullet with
       no map in it, counts as no map: use the next form.
     - **Otherwise, a map by folder.** After the lead-in, one sentence naming the files it came
       from and saying that it maps folders and packages, not files or design sections. Then one
       line per proposed code folder, indented by two spaces and starting `- `: the folder in
       backticks with a trailing slash; each package the inventory lists under it and each
       flagged entry point under it, as paths; and what it holds, in a few words, only where a
       file you read says so, citing that file and section. Where no file you read describes the
       code, each line carries the inventory's facts alone, and the opening sentence says so. When
       the approved `code_dirs` is empty, the map is one line: no code folder exists yet, and a
       line is added per folder as coding creates it.
     No bold text inside the map, and no file counts: the inventory's counts include install's own
     files.
   - **The "Invariants" body:** each one proposed with the file and line it came from, or
     "None yet." when there is none. Numbered `1.`, `2.`, ... so that rules can cite them.
   - **The "This project's protected files" body:** proposed, or the seed's "None yet." text.
6. **Write the proposal** to `tasks/start-up-proposal.md` with the Write tool, in the layout the
   writer reads: notes, then exactly `## Settings` (one fenced `json` block), `## Project
   parameters`, `## Invariants` and `## This project's protected files`.
7. **Check every path and section the proposal's bodies cite** before showing it. Each backticked
   path under `.ai-context/`, `.claude/`, `docs/` or a proposed code folder exists (Glob), and so
   does the code map's pointer, wherever it is (Glob); each quoted section name after a file and a
   comma is a heading or bold lead-in of that file (Grep). Fix the proposal, not the files. The
   suite after the write is the deterministic check of the same thing; this step keeps the first
   run from failing on it.
8. **Put the full proposal to the owner**, in the session: every value, with its source. Revise on
   his word and repeat step 7.
9. **Run the writer's check form** exactly as the approved-tools list writes it, and show its
   output whole: the diffs, and its last line, `would write` followed by the marker `started` in
   `.ai-context/`. On exit 1, show each `write_settings refused:` line, revise the proposal, and go
   back to step 7. Never run the write form.
10. **Walk the owner through the write**, one step at a time, waiting for his reply at each:
    - The exact command, with the interpreter from `.ai-context/project.json`, run from the
      project's folder in his own terminal: `<interpreter> .ai-context/tools/start-up/write_settings.py --approve`.
    - What it changes: exactly the files the check form showed, and the marker, written last.
    - Exit 0: it printed `wrote` four times. Exit 1 with `write_settings refused:` lines: nothing
      was written; he pastes them, and you revise the proposal and return to step 9. Exit 1 with a
      Python traceback: some files may be written and the marker is not; he runs it again once the
      cause is fixed, and `git status` shows what changed. Exit 2: the command was mistyped;
      nothing was written.
    - Why he runs it, not the session: the flag is the approval, and a session that could pass it
      could approve its own write (the writer's docstring).
11. **Run the suite** with the suite runner, exactly as the approved-tools list writes it, and
    report the count from its last line. A failure in `CLAUDE.md` is fixed by Edit; a failure in
    `.ai-context/project.json` is the owner's, and you say what to change.
12. **Stop.** Name the files the write changed, and say that committing them is the owner's.
    `tasks/start-up-proposal.md` stays untracked.

## What it never does

- It never runs `--approve`.
- It never edits `.ai-context/project.json`, the approved-tools list or `.claude/settings.json`.
- It never proposes a changed interpreter or a folder that does not exist.
- It never reads a file the inventory did not flag, beyond those steps 2, 4 and 7 name.
- It never commits.
