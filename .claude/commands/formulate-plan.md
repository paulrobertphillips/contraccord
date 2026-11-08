---
description: Write a plan's root index - for a topic approved as a plan or opened without assessment, or open a topic on the owner's direction where none exists; then stop
---

Formulate the root index of a topic's plan: an idea whose assessment is finished, a direction opened
without assessment, or (on the owner's direction, with no folder yet) a topic this command opens itself.
This command writes a plan's root index and nothing else: no milestone `plan.md` and no kickoff
(`.ai-context/plans.md`, "Plans in `tasks/`", "What a plan carries", "Who writes it"). The job is
the first bullet of loop step 4, and loop step 5's approval of the index. It ends when the root index is
on disk, and waits for the owner.

Topic argument, optionally followed by the owner's direction: `$ARGUMENTS`

## What to do

1. **Echo the argument and resolve the topic.** The first line of the reply, after the identity
   marker, is `Argument received: "<the argument above>"`, verbatim, including when it is empty.
   An empty argument is refused here, since there is no default plan to formulate, and you stop.
   Otherwise the first whitespace-separated token is the topic. It must fully match
   `[a-z0-9]+(-[a-z0-9]+)*`, as `.claude/commands/resume-plan.md`, "Resolve the topic", has it, and
   anything else is refused. The rest of the argument, if any, is the owner's direction.
2. **Find the folder.** `tasks/<topic>/` must exist at exactly that path.
   - **It does not exist, and there is a direction:** follow `.ai-context/routing.md`,
     "Opening a topic without assessment". It sets the conditions under which this command opens
     the topic, the question it asks first, and the order of its writes. If a condition fails, say
     which and stop, having written nothing. If they hold, ask that question and stop until the
     answer is yes. On that yes, make its writes in its order, logging the session by step 4. Then
     go to step 5. Step 3 does not run on this path, because the row was just written as (a).
   - **It does not exist, and there is no direction:** follow `.ai-context/routing.md`, "A plan folder missing on this
     host". Report "held on <host>" if either SESSION.md table has a row naming another host;
     otherwise report that no folder exists on this host and quote any SESSION.md row. Stop, write
     nothing, never route to `/assess-ideas`, never open a folder.
   - **It exists:** go to step 3. Any text after the topic is the owner's note for the plan; carry it
     into the root index (step 6). For a topic with no `assess` line and no `index.md`, opened by
     an earlier run, that text is the owner's direction instead (step 5).
3. **Check the state and the row before logging anything.** First read the topic's state from
   `.ai-context/routing.md`, "Routing". Go on if it is "Approved, not planned". Otherwise name the state you found and the handler
   that table gives, and stop, having written nothing. Then read the topic's row in SESSION.md. Go
   on only if one of these holds:
   - (a) an Active assessments row on this host with direction status `approved`;
   - (b) an Active plans row on this host whose open step is `plan sent back`.

   Anything else, you name and stop, having written nothing: no row, a row naming another host
   ("held on <host>"), or open step `plan drafted` (the index is waiting for the owner's approval or
   send-back, and a re-run would overwrite the draft the owner is reading). Keep which of (a) and (b)
   held; step 6 uses it and does not re-decide it.
4. **Log the session** with step `plan`, as `.claude/commands/resume-plan.md`, "Log the session",
   does, with `plan` as the step this caller supplies. A session whose id is already in the log
   writes no second line. For a topic this command just opened, this comes after the row is
   committed, and the line creates the folder (step 2); for an existing folder, after the checks of step 3.
5. **Read, and nothing else:**
   - `tasks/<topic>/index.md`, only where it exists: a root index sent back (step 6);
   - for a topic with an `assess` line, the `.ai-context/ideas/log.md` entry that names the topic,
     for its number and class;
   - for a topic with no `assess` line, no `assess/` file exists, and the direction is the one this
     run opened the topic with, or the argument's text after the topic (step 2). If there is
     neither, say that no direction is on disk, ask the owner for it, and write nothing more until
     it is given;
   - `tasks/<topic>/assess/recommendation.md` and the summary screen of `assess/impact_report.md`,
     each only where it exists. The impact report's detail is not read here; a slice's planner
     reads it where its brief names it;
   - `.ai-context/templates/index.md` and `.ai-context/templates/writing.md`;
   - `.ai-context/loop.md`, "The loop" and `.ai-context/plans.md`, "Plans in `tasks/`", including `.ai-context/plans.md`, "What a plan carries", and
     `.ai-context/session-record.md`, "The session record";
   - in every case, `.ai-context/README.md`, "The protected surface" and "Four standing constraints
     on proving a protection", and `.ai-context/loop.md`, loop step 9, "Escalation triggers".
6. **Write the root index, move the row, and stop.** The root index is written in this session,
   from `.ai-context/templates/index.md`, which is the list of its sections, following
   `.ai-context/templates/writing.md` (`.ai-context/plans.md`, "What a plan carries", "How they are written"). It is
   the topic's first `index.md`, except on a re-run after a send-back (below). This command deploys no planner and no
   coder (`.ai-context/plans.md`, "Who writes it"); no agent is deployed from it.

   Background carries where the topic came from, with its source:
   - for an approved idea, its `.ai-context/ideas/log.md` number and class, from the entry step 5
     read. Where no entry, or more than one, names the topic, Background says so and gives no
     number;
   - for a topic opened without assessment, the line "Opened without assessment on the owner's
     direction, <date>" and the direction exactly as the owner gave it.

   On a re-run after a send-back, the draft on disk is revised in place, keeping the Background
   sources it already carries; it is not copied into the new index's Background.

   The owner's note, if any, is quoted there too, with its date. The Resume section follows `.ai-context/session-record.md`, "The
   session record", starting on a re-run from the one on disk.

   Once the root index is on disk, and not before, write the row as `.ai-context/routing.md`,
   "SESSION.md rows" gives for `/formulate-plan`: under (a), as step 3 found it, the move; under
   (b), the update in place.

   Then **stop and wait.** This command writes no `close` line. If the owner approves the index, the
   session that receives that approval appends `close plan` at that moment (`.ai-context/routing.md`,
   "The session log"), sets the index's Status line to `approved <date>`, then makes the row write
   `.ai-context/routing.md`, "SESSION.md rows" gives at `close plan`. If the owner sends the index
   back, that session makes the row write that section gives for a send-back, and writes no close
   line. Neither is inferred from files by any command.
