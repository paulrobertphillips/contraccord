---
description: Start an assessment - the details that follow are new ideas; triage, size and recommend, then stop
---

Assess new ideas. This is loop step 2a to 2c (`.ai-context/loop.md`, "The loop"), not planning: it
ends in a recommendation and a wait for the owner's direction approval (loop step 3).

Idea argument: `$ARGUMENTS`

## What to do

1. **Echo the argument.** The first line of the reply, after the identity marker, is
   `Argument received: "<the argument above>"`, verbatim, including when it is empty. If it is
   empty, say in one line that the session is ready for ideas, and wait. Read nothing yet. If
   SESSION.md's Open section has a line beginning `Record review owed`, say in the same line that
   the `record` review runs before the ideas are triaged (step 3).
2. **Read, and nothing else:**
   - `.ai-context/ideas/rules.md`: the class key and the triage rubric; and the index table in
     `.ai-context/ideas/log.md`. Not the entry bodies, unless a check names one entry whose reason
     must be quoted;
   - `.ai-context/loop.md`, loop step 9, "Escalation triggers";
   - `.ai-context/loop.md`, "The loop", loop step 2 (2a to 2c), and `.ai-context/plans.md`, "Plans in `tasks/`".

   SESSION.md is already in context. Do not read an active plan's milestone or slice files:
   relevance is judged from the Active plans table.
3. **Triage each idea (2a)** by the rubric in `.ai-context/ideas/rules.md`, which is its only
   definition: the checks in order, then the factors. State every check and every rating, not just
   the outcome. An idea the rubric sends to `research` follows loop step 2a.
   - **The `record` review, when it is owed.** If SESSION.md's Open section has a line beginning
     `Record review owed`, first re-triage every idea the `.ai-context/ideas/log.md` index classes
     `record`, checks first (`.ai-context/ideas/rules.md`, "Revisit triggers for `record`"). Show
     each outcome, with its checks and ratings, on the step 5 screen beside the recommendation,
     and take nothing further for those ideas unless the owner says so. A changed class the owner
     agrees is written as `.ai-context/routing.md`, "What direction approval writes" gives for an idea triage
     settled with no folder. Once the outcomes are shown, remove the line by Edit and commit
     SESSION.md alone.
4. **Size each idea that triage did not settle (2b).** Apply the 3-file rule as loop step 2b defines
   it, and say the count and how it was made.
   - **Before creating a folder or logging anything,** if `tasks/<topic>/` already exists, read its
     state from `.ai-context/routing.md`, "Routing". Go on only in a state whose handler there is
     `/assess-ideas`, and only on the terms that state's row gives, including its rename of the old
     recommendation. For any other state, name the state and the handler that table gives, and
     stop, having written nothing. A new idea whose slug collides with a live topic gets a
     different slug from the owner; it is never logged into the existing folder.
   - **Held elsewhere:** if either SESSION.md table (Active plans, Active assessments) has a row
     for the topic naming another host, report "held on <host>" and stop, writing nothing.
   - **An idea with no entry.** Before creating the folder for an idea the
     `.ai-context/ideas/log.md` index does not list, append its entry (a `## <next number> ·
     <title>` heading, a `**Raised:**` line with who raised it and the date, and a `**Status:**`
     line reading `open`) and its index row (class `—`; direction approval writes the class) in
     one edit, and commit `.ai-context/ideas/log.md` alone. An idea on record already has one; a
     resumed assessment adds none.
   - When feasibility starts, create `tasks/<topic>/`, its slug following the pattern `.ai-context/plans.md`, "Plans
     in `tasks/`" gives, and log the session with step `assess`, as
     `.claude/commands/resume-plan.md`, "Log the session", does. Then add the
     topic's Active assessments row (`open`, next action "finish the assessment: `/assess-ideas`")
     and commit SESSION.md alone, as `.ai-context/routing.md`, "SESSION.md rows" says. A resumed assessment that
     already has its row gets no second one. A topic triage settled with no folder gets no row.
   - Deploy `impact-analyst` and `research-reviewer` only where loop step 2b says to. Neither needs a
     separate go inside this session. No other agent type is deployed from this command.
5. **Recommend (2c)** in one screen per idea or bundle. It opens with the four-part summary of
   `.ai-context/templates/writing.md`, "The summary", in which no idea number or rule id carries
   meaning on its own (`.ai-context/templates/writing.md`, "Identifiers"). Each problem, risk or escalation it raises states the three
   things that file asks, under `.ai-context/templates/writing.md`, "Every problem, risk or escalation". That covers what it displaces,
   anything the owner owes, a deadline it touches, and a class that did not hold. Then:
   - proceed, bundle or record, with each check and rating, the report's size, and whether the
     class held;
   - for a `record`, its revisit trigger;
   - what it displaces, and what is not recommended, with the reason;
   - anything the owner owes, and any deadline it touches.

   Then **write, present, stop.**
   - **Where a topic folder exists,** write this recommendation to
     `tasks/<topic>/assess/recommendation.md` first, inline and analyst assessments alike, so a
     `/clear` cannot lose it. Then change the row's next action to `/decide-direction <topic>` and
     commit SESSION.md alone (`.ai-context/routing.md`, "SESSION.md rows"). Then present it, tell the owner to run
     `/decide-direction <topic>`, in this session or after a `/clear`, and wait. Direction approval
     for such a topic is not taken in this command.
   - **Where triage settled the idea with no folder,** the owner's agreement is taken here. Write exactly
     what `.ai-context/routing.md`, "What direction approval writes" defines for
     it, and nothing else.
