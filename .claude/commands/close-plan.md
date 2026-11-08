---
description: End a topic - its normal close, a drop at a milestone stop, or an abandonment before it is planned - and write the session record, commit and report
---

End a topic, in the session that receives the owner's ruling that ends it. A topic ends in one of
three ways, each an occasion below. This command writes the session record itself
(`.ai-context/session-record.md`, "The session record") and does not run `/checkpoint`. Where the two
share a step, the step below names `/checkpoint`'s by its bold lead-in and runs it as written
there; this file states only what differs.

Arguments: `$ARGUMENTS`

The arguments are a topic and then an occasion, both required: an ending is never inferred.
Whoever types it, the command runs in the architecture-strategist's session, so each write below
is that seat's.

## Occasions

| Occasion | Run when | Writes, beyond steps 4, 6 and 7 | After it |
|:--|:--|:--|:--|
| `plan close` | The session has received the owner's close of the plan's last milestone: no other milestone in the root index's Milestone index is still `queued` | `close mNN` for that milestone and the `summary` run (step 3); the writes the `milestone close` row of `.claude/commands/checkpoint.md`, "Occasions", makes after the owner's close, except its close line and the row; the index's Status line set to `closed <date>`; the idea's status, `built`, in its `.ai-context/ideas/log.md` entry and index row, where the topic came from an idea, with the pointer `.ai-context/ideas/rules.md`, "Status key" gives: its roadmap entry, or for development-system work `built — topic <topic> closed <date>`, never a commit hash, because the commit that writes it is the plan-closing commit, which cannot name its own; each still-open row of the index's Deferred work added to `.ai-context/open-work.md`, "Waiting on a trigger", under the next free number; the topic's Active plans row removed (step 6); then, if no Active plans row is left, the line `Record review owed (plan closed <YYYY-MM-DD>): the next /assess-ideas triage runs it first.` added to SESSION.md's Open section, with the date from step 2 (`.ai-context/ideas/rules.md`, "Revisit triggers for `record`") | The plan is closed |
| `plan drop` | The session has received the owner's ruling dropping a planned topic at a milestone stop: the first token of the row's open step is `mNN` or `mNNplan` | The `close` line of the open window and the `summary` run (step 3); each milestone not yet closed marked `dropped <date>` in the index's Milestone index, and the owner's words, with the date, recorded as a cross-milestone decision (`.ai-context/templates/index.md`, "Milestone index"); the topic's Active plans row removed (step 6); where the topic was assessed, the owner's ruling, with its date, in the idea's `.ai-context/ideas/log.md` entry | The plan is dropped |
| `plan abandon` | The session has received the owner's ruling ending a topic that is not planned (`.ai-context/routing.md`, "Reading the log") and has a row in either SESSION.md table: an assessment open or stopped part-way, a direction approved, or a root index drafted or sent back. Not a topic in the state "Assessed, undecided": the owner declines that one at `/decide-direction <topic>`, as a direction decision with its own record (`.ai-context/routing.md`, "What direction approval writes") | The topic's row removed from whichever table holds it (step 6); where the topic was assessed, the owner's ruling, with its date, in the idea's `.ai-context/ideas/log.md` entry. No `close` line and no `summary`: no milestone window was opened | The topic is abandoned |

A topic was assessed when its log has an `assess` line. A topic opened without assessment has no
idea entry; the report says so. After any occasion nothing on the topic runs: no agent is
released for it and no row is written for it again.

## What to do

1. **Resolve the arguments.** Begin the report by echoing the arguments above. Refuse and stop,
   naming the condition that failed and writing nothing, unless all of these hold:
   - the first word is the topic, fully matches the pattern `.claude/commands/resume-plan.md`,
     "Resolve the topic", gives, and names an existing `tasks/<topic>/`;
   - the rest is exactly one of the three occasions above;
   - this session received the owner's ruling the occasion names, never one inferred from files;
   - the topic meets that occasion's "Run when". Where it meets another's instead, name that one:
     a milestone still `queued` at `plan close` is `/checkpoint <topic> milestone close`, and a
     topic not yet planned ends by `plan abandon`. A drop whose open step is in a slice is
     refused, naming the open step: a drop is made only at a milestone stop;
   - no agent this session deployed on the topic is still running. An ending never leaves an
     agent writing into a topic that has ended.
2. **Gather the state,** as `.claude/commands/checkpoint.md`, "Gather the state", gives.
3. **Append the close line, then run `summary`,** at `plan close` and `plan drop` only. Append the
   line by Edit to `tasks/<topic>/_ai_session_id.log`, before step 6 removes the row, and only
   when the log does not already have it:
   - at `plan close`, `close mNN` for the last milestone, which the owner closed in this session;
   - at `plan drop`, the `close` of the window that is open, the first token of the row's open
     step: `close mNN` at a milestone's close, `close mNNplan` while its `plan.md` is owed,
     drafted or sent back (`.ai-context/routing.md`, "The session log").

   Once that line is in the log, run the `summary` command on the approved-tools list the
   architecture-strategist's definition points at, for this topic, exactly as that list writes it.
   If it exits non-zero, the ending goes on, the commit carries no cost line, and the report
   names the `summary` as owed with its exit code.
4. **Update the plan's Resume section,** as `.claude/commands/checkpoint.md`, "Update the plan's
   Resume section", gives, including its rule for a topic with no `index.md`. The steps that rule
   says still run are, here, steps 5 to 8.
5. **Make the occasion's other writes,** as "Occasions" lists them, by Edit: `index.md` and
   `plan.md`, the ideas-log entry and index row, and `.ai-context/open-work.md`.
6. **Edit SESSION.md,** as `.claude/commands/checkpoint.md`, "Edit `.ai-context/SESSION.md`,
   never Write it", gives, with these differences. The topic's row is removed, from whichever table
   holds it, never changed, so that step's rules for the open step do not apply; an Active
   assessments table left with no rows becomes the line `None.`. `Reason:` is this command's
   occasion. The suite runs after this step's edits and step 5's, so that it reads every tracked
   file this command changed.
7. **Commit,** as `.claude/commands/checkpoint.md`, "Commit", gives: `.ai-context/SESSION.md` and
   each tracked file step 5 changed. At `plan close` and `plan drop` the message quotes the
   `summary` output's cost line (`.ai-context/routing.md`, "The cost trace").
8. **Report,** as `.claude/commands/checkpoint.md`, "Report in one screen", gives. A `summary`
   that failed is one of the problems it raises. Its closing line is the one for an occasion
   after which the session waits on the owner.

## What not to put in it

As `.claude/commands/checkpoint.md`, "What not to put in it", says: no `.env` value, ever.
