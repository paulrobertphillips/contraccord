---
description: Decide the direction of an assessed, undecided topic (`.ai-context/routing.md`, "Routing") - present its recommendation, take the owner's decision, write what approval writes, then stop
---

Decide the direction for an idea whose assessment is finished but not yet approved. This is loop step 3
(`.ai-context/loop.md`, "The loop"), not planning: it ends in the owner's decision, recorded, and a wait.

Topic argument: `$ARGUMENTS`

## What to do

1. **Echo the argument.** The first line of the reply, after the identity marker, is
   `Argument received: "<the argument above>"`, verbatim, including when it is empty.
2. **Resolve the topic.** Never fuzzy-match, never choose by recency. Every refusal names the
   condition that failed, and you stop.
   - **Empty:** refused. There is no default topic to decide. Point at `/assess-ideas` for a new idea.
   - **Non-empty:** it must fully match `[a-z0-9]+(-[a-z0-9]+)*`, as `.claude/commands/resume-plan.md`,
     "Resolve the topic", has it. Anything else is refused.
   - **Held elsewhere:** `tasks/<topic>/` does not exist at exactly that path, and SESSION.md has a
     row in either table (Active plans, Active assessments) for the topic naming a different host.
     Report "held on <host>".
3. **Check the state before logging anything.** Read the topic's state from
   `.ai-context/routing.md`, "Routing". If it is "Assessed, undecided", go on.
   Otherwise name the state you found and the handler that table gives, and stop.
4. **Log the session** with step `assess`, exactly as `.claude/commands/resume-plan.md`, "Log the
   session", does.
5. **Read, and nothing else:**
   - `tasks/<topic>/assess/recommendation.md`;
   - `.ai-context/ideas/rules.md`, the class key; and the index table in `.ai-context/ideas/log.md`;
   - `.ai-context/loop.md`, "The loop", loop step 3, and `.ai-context/plans.md`, "Plans in `tasks/`";
   - `.ai-context/loop.md`, loop step 9, "Escalation triggers".

   Not the body of `assess/impact_report.md`: the recommendation is its summary.
6. **Present the recommendation in one screen,** from the file. It opens with the four-part
   summary of `.ai-context/templates/writing.md`, "The summary", taken from the file where the file
   has one. Then: the direction recommended, the
   checks and ratings, the report's size, what it displaces, and anything the owner owes. Then **stop and
   wait** for the owner's decision.
7. **On the owner's decision,** write exactly what `.ai-context/routing.md`, "What
   direction approval writes" defines for that decision, and nothing else. Then name the next
   command: `/formulate-plan <topic>` for `plan`, none otherwise.
