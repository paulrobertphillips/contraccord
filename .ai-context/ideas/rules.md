# Ideas log: rules

Things worth considering that are not on the roadmap. The ideas themselves, and their index,
are in `.ai-context/ideas/log.md`; this file holds the rules for them. Append-only: an idea
whose plan closes is marked `built`, with a pointer left in its entry; an idea that
gets rejected stays, with the reason.

These rules are written to be the same in every project that uses them. The words in them that
differ from project to project (the owner, the roadmap, the recorded facts, live risk, the cost
policy and the class key's start date) are defined in `CLAUDE.md`,
"Project parameters".

Priority is the architecture-strategist's assessment, not a commitment. The owner sets direction.

**Status key** — `open` (worth doing, unscheduled) · `research` (needs evidence
before it can be planned) · `deferred` (blocked on something) · `rejected` (with
the reason, kept so it is not re-proposed) · `superseded` (replaced by a later
decision, with a pointer to it) · `built` (its work closed; the pointer is its roadmap
entry, or for development-system work the topic that built it and the date that work closed;
when it is written, and by whom, is `.ai-context/routing.md`, "The ownership table")

**Class key** — sits beside the status, not in place of it. `plan` (worth a plan
on its own) · `bundle:<theme>` (worth doing together with other open ideas on the
same theme; becomes a plan when the members add up to a plan's worth of work, or
one of them turns urgent) · `record` (**not worth it today, whatever its size**;
keeps its reason and a revisit trigger). The class is provisional until a
feasibility report confirms or changes it. A rejected idea has no class. An idea
written before the class key's start date has no class until it is next touched.

### Triage rubric

This is the single definition. `.ai-context/loop.md` loop step 2a and `/assess-ideas`
point here and do not restate it. Its project-specific words are
defined in `CLAUDE.md`, "Project parameters".

**Checks, in order. The first one that applies settles the outcome.**

1. **Already decided.** Rejected or superseded in the log, and nothing has changed
   since: no new measurement, no failed execution, no change in a fact its reason
   names. Triage stops and quotes the reason.
2. **Contradicted by a recorded fact.** The idea cannot work as stated, because of
   something already measured or recorded (one of the recorded facts, or a
   measurement in an entry in the log). Recommend `rejected`, quoting the fact. The owner
   decides the rejection.
3. **Would relax an invariant.** Status becomes `research`: `research-reviewer`
   for the outside evidence, and `impact-analyst` if the 3-file rule trips. The
   class stays provisional until that evidence exists, and the direction is
   the owner's under the escalation rules, never routine.
4. **Blocked.** Something it needs is not built, or an outside service it needs
   was measured not to work for us. `record`, with the blocker as its trigger.
5. **Would add a cost.** It must meet the cost policy. If not: `record`, with the
   policy's threshold as its trigger. Applies only to ideas that add a cost, as the
   cost policy defines one.

**Factors, for an idea no check settled.** Each is rated low, medium or high.

- **Size** (blast radius): small is 3 or fewer code files (the 3-file rule's
  definition, `.ai-context/loop.md` loop step 2b); medium is 4–10; large is more than 10, or any
  protected surface.
- **Relevance:** high if it shares files with an active plan; medium if it is the
  roadmap's next item; low if unrelated. **High relevance means "next, or amend the
  active plan with the owner's approval", never "fold it in".** The approved scope does
  not grow by adjacency, and an idea's freshness is not urgency.
- **Cost of delay:** high is a deadline, data lost if not captured, or live
  risk now; low is nothing degrades.
- **Value:** high if it unblocks a roadmap item or reduces live risk; low if it is
  a convenience.

**From factors to a class.**

- `record`: low cost of delay and low relevance, whatever the size.
- `plan`: medium or large, with high value or high cost of delay.
- `bundle`: shares a theme with another open idea, and none is urgent alone.
- Small, relevant and valuable: not `record`. Its class is `plan`, a topic of its own, or
  `bundle:<theme>` if it joins a bundle.

There is **no weighted score.** The ratings are estimates made before the
feasibility report, and a number would look more precise than they are. Every
recommendation shows each check and rating, so the owner approves the reasoning, not
just the label.

**Revisit triggers for `record`.** Each one carries its **own trigger**, written
when it is recorded: a blocker, the cost policy's threshold, or a date. There is
also **one standing trigger for every `record`**: a plan closes and no other plan
is open. Then every `record` is re-triaged, checks first, before anything new is
recommended. A plan close that leaves no plan open marks the review owed
(`.claude/commands/close-plan.md`, "Occasions"), and `/assess-ideas` runs it at its next
triage (`.claude/commands/assess-ideas.md`, step 3).
