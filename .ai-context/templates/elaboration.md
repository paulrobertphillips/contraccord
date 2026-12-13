# Elaboration standard

**What this is about.** How to explain one item put to the owner, such as an escalation, a
sentence in a plan or a review finding, to someone who has not followed the work. `/elaborate`
writes to it.

**Why it matters.** The owner's approval is the only control at every gate. A stop report is kept
to one screen and assumes its reader has followed the milestone. When he has not, he either
approves what he does not fully understand or rebuilds the context himself.

**What is being done.** One test every elaboration must pass, what to read before writing, and the
order of the answer. It is separate from `.ai-context/templates/writing.md`, which compresses for a
reader who has followed the work.

**Expected outcome.** The owner can rule on the item from the elaboration alone, and can check each
thing it says against the file it came from.

## The first rule

An elaboration that could be written from the item's own summary fails this standard.

The summary on the page is what the owner already read and did not follow. What he usually lacks
is not the item but the system's own ideas that it rests on: what a slice is, why a file is
protected, what an escalation is for. So an elaboration carries what the item assumes: the
definition of each term it rests on, the reason the rule exists, and the facts of this case.

Check it before answering. Set the item's own text aside and ask whether any part of the
elaboration could have been written from that text alone. If one could, that part fails: read what
the read budget names for it and write it again.

## Read budget

Read these, per concept, and nothing more:
- **The item.** The item itself, in the file that holds it, and the sections of other files it
  cites.
- **One altitude up.** The Summary of the document above the item's, and that document's entry for
  the item's slice or milestone. For an item in a kickoff or a slice's review, that document is the
  milestone's `plan.md`; for an item in a `plan.md`, the topic's root `index.md`.
- **Each term the item rests on.** The section that defines it, from the table below. For a term
  not in the table, look for its heading or bold lead-in in the contract's files (README, "The
  contract's files"). If there is none, say that the term is defined nowhere, rather than define it
  yourself.
- **The reason for each rule the item applies.** The one decision row that made the rule, found by
  its id from the second table below. If no row gives a reason, say so; do not supply one.

If the elaboration needs more than this, stop reading and say what is missing.

| Term | Where it is defined |
|:--|:--|
| slice, milestone, kickoff, root index | loop step 4, "A plan has three altitudes, and each is written by one role"; `.ai-context/plans.md`, "What a plan carries" |
| verbatim slice, exact text | `.ai-context/plans.md`, "The verbatim slice" |
| the go, adjudication | loop step 9, "Inside a milestone there is no scheduled stop"; loop step 6 |
| fix round | `.ai-context/routing.md`, "A fix round is part of its slice, not a slice of its own" and "A fix" |
| fix slice | loop step 9, "When the milestone-close review finds something to fix" |
| slice review, milestone-close review | loop step 7, "The slice review" and "The milestone-close review" |
| must fix, worth considering | `.claude/agents/reviewer.md`, "How to report" |
| a stop, the owner's gates | loop step 9, "The owner's gates" |
| escalation | loop step 9, "Escalation triggers" |
| trivial resolution | loop step 9, "Anything unexpected that is more than trivial" and "What a trivial resolution still owes" |
| acceptance criterion, closed-slice expectations | `.ai-context/templates/plan.md`, "Acceptance criteria" and "Closed-slice expectations" |
| protected surface, protected file | README, "The protected surface" |
| mutation, mutation set | README, "Four standing constraints on proving a protection"; `.ai-context/plans.md`, "A slice that adds or depends on a protection carries the full MUTATION SET" |
| proof debt | `.ai-context/development-principles.md`, "The stopping rule for proof debt" |
| suite count, baseline | `.ai-context/plans.md`, "Counts are arithmetic from a named measurement" |
| session record, open step, checkpoint | `.ai-context/session-record.md`, "The session record" |
| architecture-strategist, planner, coder, reviewer, impact-analyst, research-reviewer | README, "The roster" |
| an idea's class or status | `.ai-context/ideas/rules.md`, "Class key" and "Status key" |
| a principle, a development principle | `.ai-context/principles/rules.md`, "The principles"; `.ai-context/development-principles.md`, "The principles" |
| an invariant of the project | `CLAUDE.md`, the heading that starts with the `invariants_heading` value in `.ai-context/project.json` |

| An id like | Is a decision recorded in |
|:--|:--|
| D1 | the milestone's `plan.md`, in its section `.ai-context/templates/plan.md`, "Decided in this plan" names |
| C1 | the topic's root `index.md`, in its section `.ai-context/templates/index.md`, "Cross-milestone decisions" names |
| R and a number | `.ai-context/principles/log.md`, "Decision log" |
| a three-digit idea number | `.ai-context/ideas/log.md`, the entry with that number |

## The answer, in this order

1. **What it is, and why the system has it.** The rule, role or document the item is about, said
   plainly, and the reason the system has it, taken from its decision row. Assume nothing.
2. **What this instance is.** What happened here, with its numbers and files. If it is a problem,
   a risk or an escalation, give the three statements `.ai-context/templates/writing.md`, "Every
   problem, risk or escalation" asks for, worded as that section words them.
3. **What each option changes.** For each option, what changes in the system, the plan or the
   owner's next step, and what it costs. If nothing is asked of the owner, say so.
4. **The recommendation.** The writer's, labelled with its role: the architecture-strategist's in `/elaborate`, the
   planner's or reviewer's under an item in its own file. It is not a ruling.
5. **What the owner owes, and by when.** The ruling or approval asked of him, where it is asked,
   and any date that binds it, or "no date".
6. **Where each term comes from.** Each term the elaboration kept, with its meaning in one line and
   the file and section that define it.

**Terms.** Explain each term at its first use, in plain words, and drop a term where plain words
do. An id never stands alone: say what it names (`.ai-context/templates/writing.md`,
"Identifiers").

**Length.** As long as the first rule needs, and no longer.

**This is not a stop report.** A stop report follows `.ai-context/templates/writing.md` and stays
one screen. An elaboration answers the owner's question about one item, so it does not open with
that file's four-part summary: built on it, the cheapest answer is the summary already on the page.
