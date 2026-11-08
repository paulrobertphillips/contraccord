---
description: Resume one planned plan after a /clear or a compaction (state per `.ai-context/routing.md`, "Routing"), at the record's altitude - reconcile the record with git and ListAgents, then stop
---

Resume a plan that is mid-flight. This is a reconciliation, not a start of work: it ends in a
one-screen report and a wait.

Topic argument: `$ARGUMENTS`

`.ai-context/SESSION.md` is already in context: the `SessionStart` hook printed it,
on `startup`, `clear`, `compact` and `resume` alike; that it fires on `resume` in the VS Code
extension is unverified. Do not re-read it; if it is not in context, read it once and say so in
the report. The plan layout is in `.ai-context/plans.md`, "Plans in `tasks/`", "Layout"; the session-log
format is in `.ai-context/routing.md`, "The session log"; the Resume schema is in `.ai-context/session-record.md`, "The session record".

## What to do

1. **Echo the argument.** The first line of the report, after the identity marker, is
   `Argument received: "<the argument above>"`, verbatim, including when it is empty.
2. **Resolve the topic.** Never fuzzy-match, never choose by recency.
   - **Empty:** count the rows in SESSION.md, "Active plans". One → that row's topic is the
     topic; the folder check below still runs on it. None → say so, then stop. Two or more → list
     them and ask which, then stop.
   - **Non-empty:** it must fully match `[a-z0-9]+(-[a-z0-9]+)*`. Anything else (a path, a slash,
     a dot, an uppercase letter) is refused, and you stop.
   - **The folder check, on every path** (empty argument included, once it has resolved to a
     topic): `tasks/<topic>/` must exist at exactly that path. If it does not, and either SESSION.md
     table has a row for that topic naming a different host, report "held on <host>" and stop.
     Otherwise report that no plan folder for the topic exists on this host, quote the SESSION.md
     row if there is one, and stop. Never point at `/assess-ideas` or `/formulate-plan`: a missing
     plan is the owner's to rule on (`.ai-context/routing.md`, "Routing", "A plan folder missing on this host").
3. **Check the state before logging anything.** Read the topic's state from
   `.ai-context/routing.md`, "Routing". Go on only if it is "Planned". For every
   other state, name the state you found and the handler that table gives, and stop, having written
   nothing. This command never plans.
4. **Gap check, always.** Run `git log --oneline -15` and compare it with the Resume section's
   `Last commit when written`. Commits after that sha are work the record does not describe. After a
   clear that usually means nothing is missing; after an auto-compaction it means the lossy summary
   is the only record of why, so say which commits those are.
5. **Run `ListAgents`.** Mark every agent named in the Resume section found or LOST. Subagent ids do
   not survive a `/clear` (measured 2026-10-08), so LOST is the expected answer after one; the
   `holds` note is what lets a successor be briefed. Wait for an agent still running; never deploy a
   duplicate over it. Any other agent is never resumed: its successor is a fresh deployment briefed
   from the `holds` note. A resume deploys no agent. Output found for an agent recorded
   `running`, or `failed`, is unverified, whether the agent is found or LOST; a `returned` agent's
   output is not made unverified by its id being LOST (`.ai-context/session-record.md`, "A `/checkpoint`
   mid-slice", its second bullet, and `.ai-context/session-record.md`, "`Agents`").
6. **Pick the altitude, then read.** Each check below that refuses stops the command having written
   nothing, so step 7 does not run.
   1. Take the topic's Active plans row. If there is none, the plan is closed or dropped: report
      that and stop.
   2. Take the open step's first token, without backticks. If it is not one of the session record's open-step
      forms (`.ai-context/session-record.md`, "The session record"), or the log already has a `close` line for that step, the record is
      stale. Report it under `.claude/commands/resume-plan.md`, "If the record does not hold up" and stop.
   3. If the first token is `stepNN`, report that `.ai-context/session-record.md`, "The session record", gives no altitude for
      the older layout, quote the row, and stop.
   4. Otherwise take the altitude from the first token, as `.ai-context/session-record.md`, "The session record", says ("The
      first token also gives the altitude …"). Read exactly what `.ai-context/loop.md`, "How much of a plan to read" lists
      for that altitude, and nothing else. Honour the Resume section's `Do not read` line: it is
      the valuable half.
   5. Inside a milestone, check the row's phase against the slice's folder; for a verbatim slice,
      against its subsection of `plan.md`'s `## Adjudication` (`.ai-context/session-record.md`, "The Resume section", which also
      gives the `; <role> running` exception). A disagreement is reported, never corrected.
7. **Log the session** if this session's id is not yet in `tasks/<topic>/_ai_session_id.log`. Take
   the id from the hook's `Session id:` line, the host from the same line, the timestamp from
   `date -Iseconds`, and the step (here, the first token of the SESSION.md row's open step, one
   token with no space; a caller that supplies its own step uses that). Append by Edit. If the id is
   not visible, write nothing and say so: a placeholder id is a fabricated value that looks like
   data.
8. **Report in one screen.** Open with the four-part summary of `.ai-context/templates/writing.md`,
   "The summary". Then:
   - where the plan stands, and whether the record matched git and ListAgents
   - the next action, taken from the SESSION.md row, as one imperative sentence
   - anything the record claimed that you could not confirm

   Each problem among these states the three things in `.ai-context/templates/writing.md`, "Every
   problem, risk or escalation".

   **When the open step is `mNNplan owed`,** the next action is the owner's permission to formulate that
   milestone's `plan.md`, asked as `.ai-context/loop.md`, loop step 9, "The owner's gates", the
   bullet on naming protected files, gives. Use the row's text where it already names those files.
   Where it does not, form the expectation from the root index's row for that milestone against
   README, "The protected surface", and mark it as your own expectation.

   Then **stop and wait** for the owner's go. Do not deploy an agent or edit anything other than the
   session log on the strength of a resumed record alone.

## If the record does not hold up

If the Resume section is missing, or the gap check shows the record is badly stale, or step 6 found
no row or a stale open step, resume is not available and reconstruction is the job. Say so
plainly. Reconstructing from git and the index is a
different task with a different cost, and presenting it as a resume is how a session spends an hour
before anything is reportable. A record that read as current while being wrong is a finding to
report, not something to correct silently.
