---
description: Write the session record for one plan at one occasion, commit it, and report what is safe to clear
---

Write the session record now, so this session can end without losing anything. The session record
is `.ai-context/SESSION.md` and the plan's Resume section; its schema is `.ai-context/session-record.md`,
"The session record".

Arguments: `$ARGUMENTS`

The arguments are a topic and then an occasion; with no occasion it is `on demand`. Whoever types
it, the command runs in the architecture-strategist's session, so each write below is that seat's.

## Occasions

| Occasion | Run when | Writes, beyond steps 4, 6 and 8 | After it |
|:--|:--|:--|:--|
| `slice close` | The architecture-strategist has adjudicated a slice's last review as APPROVE with no fix round pending, or the owner has declined or deferred its fix round (`.ai-context/routing.md`, "The session log") | The slice's heading in `plan.md` marked closed, in the form `.ai-context/templates/plan.md`, "Slices" gives; `close mNNsNN` (step 5); the row's open step moved to the next slice's `kickoff owed`, or `go owed` if that slice is verbatim, or `mNN — review owed` after the last slice | Returns, and the loop goes on (`.ai-context/loop.md`, loop step 9) |
| `milestone close` | Once before the architecture-strategist reports the milestone-close review to the owner, and again in the session that receives the owner's close of a milestone that is not the plan's last (the last milestone's close is `/close-plan`'s: `.claude/commands/close-plan.md`, "Occasions") | Before the report: the row's open step `mNN — awaiting the owner's close`. After the owner's close: `close mNN` (step 5); in `index.md`, the milestone's Milestone index cell set to `complete <date>`, each still-open row of `plan.md`'s Deferred or follow-on work copied into Deferred work with its Disposition, and Required next planning step rewritten; `plan.md`'s Status line set to `closed <date>`; the row's open step `mNNplan owed` for the next milestone (step 6) | Stops |
| `escalation` | Once when an escalation trigger has fired, before the report to the owner (`.ai-context/loop.md`, loop step 9), and again in the session that receives the owner's ruling, once that ruling is written into the `## Adjudication` where the item was escalated. The second run is made every time, even when another occasion follows at once | Before the report: the escalation among the Resume section's owed items; the row's next action is the owner's ruling. After the ruling: that owed item replaced by a pointer to the ruling, naming the file whose `## Adjudication` holds it; the row's next action is what the ruling releases; `Reason:` is `escalation ruled`. Neither run appends a close line | Returns. Before the report, the report and the wait are loop step 9's; after the ruling, the loop goes on (`.ai-context/loop.md`, loop step 9) |
| `failed deployment` | Deploying an agent has failed, or a permission was denied, before the report to the owner (`.claude/agents/architecture-strategist.md`, "Role boundaries") | The agent's entry in the Resume section's `Agents`, state `failed`, naming the path it left as unverified (`.ai-context/session-record.md`, "`Agents`"); `; <role> running` removed from the row's open step; the row's next action is the owner's go for a successor | Returns; the report and the stop are that definition's |
| `agent deployed` | The architecture-strategist has recorded a go and deployed an agent, or recorded an agent's return (`.ai-context/session-record.md`, "`Agents`"). A coder is the exception: the run starts once its go is recorded, and the coder is deployed after step 8, so that step 6's suite run checks the row while no coder is running and the commit lands before it starts. The coder's id is added to its entry once the deployment returns it, before step 9 | The agent's entry in the Resume section's `Agents`: role, id, state (`running` or `returned`), its `holds` note and the output it leaves; while it runs, `; <role> running` after the row's open step | Returns, and the loop goes on (`.ai-context/loop.md`, loop step 9) |
| `on demand` | The owner types `/checkpoint`, anywhere | Nothing more | Stops |

**"Stops"** means the command stops at the slice's next safe point, never at its close, releases no
new agent, and no new work starts after it; an agent already running is waited for, never stopped
and never duplicated (`.ai-context/session-record.md`, "A `/checkpoint` mid-slice"; the phases are in
`.ai-context/templates/plan.md`, "Slices"). At the other occasions the command writes, commits,
reports and returns.

## What to do

1. **Resolve the arguments.** Begin the report by echoing the arguments above. The first word is
   the topic; the rest, if any, is the occasion. The topic, if given, must fully match
   `[a-z0-9]+(-[a-z0-9]+)*` and name an existing `tasks/<topic>/`; otherwise refuse and stop. The
   occasion must be exactly one of the six in "Occasions"; otherwise refuse and stop, naming what
   was given. At `escalation`, the run is the one after the ruling when this session has received the
   owner's ruling on an escalation the Resume section lists as owed and has written it into its
   `## Adjudication`; otherwise it is the one before the report. With no
   arguments, the topic is the one this session wrote a `session` line into, and the occasion is
   `on demand`. If there is no such topic, update the global sections only. If neither SESSION.md
   table has a row for the topic, it is closed, dropped or abandoned (`.ai-context/routing.md`,
   "SESSION.md rows"): add no row, append no close line, make no other write
   of the occasion, update the global sections only, and say so in the report.
2. **Gather the state** — `git rev-parse --short HEAD`, `git log -1 --format=%s`,
   `git status --short`, `hostname`, and the current local time (`date "+%Y-%m-%d %H:%M %Z"`).
3. **Reach the safe point,** at the occasions that stop. Finish the phase the slice is in only
   where that needs no new agent. A returned coder not yet recorded is recorded as
   `.ai-context/plans.md`, "Review files" gives that record to the architecture-strategist (for a
   verbatim slice, in its subsection of `plan.md`'s `## Adjudication`); one already recorded is not
   recorded again. An agent still running when the session must end is recorded as
   `.ai-context/session-record.md`, "A `/checkpoint` mid-slice", gives.
4. **Update the plan's Resume section** in `tasks/<topic>/index.md`, by Edit. If that file does
   not exist, skip this step, say so in the report, and never create the file:
   `.ai-context/routing.md`, "Routing", reads its existence as a root index written. Steps 6, 7, 8
   and 9 still run. Step 5 writes no close line for such a topic.
   - `Written:` with the time and `on <host>`.
   - **`Last commit when written`: the sha from step 2,** never "this one" or any other
     self-reference: the commit that carries the record is the one after it.
   - `Last closed`, plan-local owed items and escalations, and the two reading lines. The
     `Do not read` line is the valuable half — name the expensive things that look relevant and
     are not.
   - **Agents:** run `ListAgents` rather than trusting memory. For every agent this session
     deployed on the plan that a successor might need, record it with the fields
     `.ai-context/session-record.md`, "`Agents`" lists, and no others.
5. **Append a close line only if this session earned it.** By Edit, to
   `tasks/<topic>/_ai_session_id.log`, before committing, and before step 6 writes the row. The
   only lines this command may append:
   - `close mNNsNN`, only at `slice close`, and only when in this session the
     architecture-strategist adjudicated that slice's last review as APPROVE, or the owner declined
     or deferred its fix round, and no fix round is pending (`.ai-context/routing.md`, "The session log").
   - `close mNN`, only at `milestone close` after the owner's close, and only when the owner
     closed the milestone in this session.
   - Only when that line is not already in the log.
   - **Never** `close assess`, `close plan`, `close mNNplan` or `close stepNN`, nor the `close` a
     drop writes: their writers are in `.ai-context/routing.md`, "The session log", and
     `.claude/commands/close-plan.md`, "Occasions". If this session received one and its line is
     missing, do not write it; name it as missing in the report.
   - An event is one this session saw happen, never one inferred from files.
6. **Edit `.ai-context/SESSION.md`, never Write it.** Change the topic's row, in whichever table
   (Active plans, Active assessments) holds it, and the global lines (`Written:`, Repo, Open,
   Deadline watch) only where they changed. Another session may own another row; leave it alone.
   - **The open step is written in one of the session record's forms** (`.ai-context/session-record.md`, "The session record", the
     open-step list). If the row on disk is in none of these forms, replace it and report the old
     value as a stale record (step 9).
   - **After a `close mNN` with milestones left,** the open step is `mNNplan owed` for the next
     milestone in the root index's order, which is not always the next number. The next action is
     the owner's permission to formulate that `plan.md`, asked as `.ai-context/loop.md`, loop step 9,
     "The owner's gates", gives (`.ai-context/routing.md`, "SESSION.md rows").
   - **`Written:` is replaced whole, never extended,** as `.ai-context/session-record.md`, "The
     session record", gives. `Reason:` is the occasion, or `escalation ruled` at the run after an
     escalation's ruling.
   - **Suite:** run the suite runner exactly as the approved-tools list writes it,
     after this step's other edits, so that the SESSION.md schema test reads them. Write the
     counts from the last line it prints, without the time, with the sha from step 2 and `architecture-strategist`. While a
     coder is running, do not run it: carry forward the last measured count with its sha and who
     measured it, and do not present it as fresh. If it exits non-zero, write what it printed,
     never an older count; correct a SESSION.md failure by Edit and run it again, and name any
     other failure in the report (step 9).
7. **Make the occasion's other writes,** as "Occasions" lists them, by Edit: `plan.md` and
   `index.md`.
8. **Commit** `.ai-context/SESSION.md`, staging it by name. Step 7's files are under `tasks/`,
   and nothing under `tasks/` is tracked. The message names the occasion, what closed and what is
   owed.
9. **Report in one screen.** Open with the four-part summary of `.ai-context/templates/writing.md`,
   "The summary". Then: the topic, the occasion, what landed, what is owed and by whom, and the
   next action. Each problem the report raises (a stale record replaced, a close line missing and
   not written, an agent left running) states the three things in
   `.ai-context/templates/writing.md`, "Every problem, risk or escalation". Then one closing line,
   which depends on the occasion:
   - At `on demand`, `milestone close`, `escalation` and `failed deployment`, after which the
     session waits on the owner: whether it is safe to `/clear`. It is safe only once no
     agent this session deployed is still running. If one is, name it and say that clearing means
     its report never arrives, and a successor is briefed from its `holds` note.
   - At `agent deployed` and `slice close`, where the loop goes on without the owner: never that it
     is safe to `/clear`. Name what is running or what deploys next, and say not to clear because it
     reports to this session. Then say what is known of `/compact`: one manual compaction has
     left a running coder still reporting to its session, and nothing more is measured.

## What not to put in it

No `.env` value, ever. Nothing in either schema asks for a secret; keep it that way.
