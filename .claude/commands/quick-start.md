---
description: Walk a new user through how the system works and what to do first; reads, writes nothing
---

Answer a new user's questions about the system, starting from nothing. It reads, answers in the
session, and stops.

Question argument: `$ARGUMENTS`

## What to do

1. **Echo the argument.** The first line of the reply, after the identity marker, is
   `Argument received: "<the argument above>"`, verbatim, including when it is empty. A non-empty
   argument is the user's first question; an empty one means "where do I start".
2. **Read** `docs/contraccord.html` and `.ai-context/README.md`, and the `description` line of each
   file in `.claude/commands/`. Check whether the markers `installed` and `started` exist in
   `.ai-context/`. Nothing else, unless the user's question names a rule file; then that file's
   section.
3. **Answer** in plain words. On an empty argument, in this order: what the system is, the owner's
   approval points, the commands, then what to do next. If the marker `started` is absent, the next
   step is `/start-up`; if it is present, `/assess-ideas` or `/formulate-plan`. Then wait for
   questions. Each answer cites the file and section it came from.

## What it never does

- It writes nothing: no file, no record, no commit.
- It runs nothing.
- It deploys no agent.
- It rules on nothing.
