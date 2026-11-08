---
description: Explain one item put to the owner - an escalation, a plan item or a review finding - for someone who has not followed the work; reads, writes nothing, rules on nothing
---

Explain one item to the owner, to the standard in `.ai-context/templates/elaboration.md`. This
answers his question; it is not a step of the loop. It reads, answers in the session, and stops.

Item argument: `$ARGUMENTS`

## What to do

1. **Echo the argument.** The first line of the reply, after the identity marker, is
   `Argument received: "<the argument above>"`, verbatim, including when it is empty.
2. **Find the one item.** Never guess between two.
   - **Empty:** the item is the one in your last report to the owner in this conversation. If that
     report raised more than one, list them, ask which, and stop. If there is none in this
     conversation, as after a clear, ask him to name the item, and stop.
   - **Non-empty:** a file and an item in it (a kickoff's path and an item id, say), an item id
     shown in this conversation, or quoted text. If it does not lead to exactly one item, say what
     you could not find, and stop.

   Then name the item and the file that holds it, on the reply's next line.
3. **Read** what `.ai-context/templates/elaboration.md`, "Read budget" names for this item, and
   nothing else, using Read, Grep and Glob. It may reach past `.ai-context/loop.md`, "How much of a
   plan to read": that section bounds a session doing the work, and this command does none.
4. **Write the explanation** in the order `.ai-context/templates/elaboration.md`, "The answer, in
   this order" gives. Check it against `.ai-context/templates/elaboration.md`, "The first rule"
   before you send it. Use no writing skill.
5. **Stop.** If the owner then rules, his ruling is taken where it would have been taken without
   this command.

## What it never does

- **It writes nothing.** No file in the repository, no session record, no session-log line, no
  commit and no `/checkpoint`. So it is safe at any point, mid-milestone included, and leaves no
  record stale.
- **It explains; it does not rule.** It may give the architecture-strategist's recommendation,
  labelled as such. It never resolves the item, writes a ruling, amends a plan or deploys an agent.
- **It answers in the session.** When the answer runs past about two screens, it offers a published
  page, and makes one only if the owner asks. The item stays on disk, so the answer can be asked
  for again after a clear.
