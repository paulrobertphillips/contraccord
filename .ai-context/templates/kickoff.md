## Kickoff - M<N> S<k> - <slug>

**Date:** <YYYY-MM-DD>, at `<sha>`  
**Author:** `planner`  
**Slice:** `plan.md` M<N> S<k>  

<!-- Template. The contract it serves is `.ai-context/plans.md`, "Plans in `tasks/`".
One slice's executable contract: `tasks/<topic>/mNN/sNN/kickoff.md`. Written by a fresh `planner`,
once per slice, after the slice's predecessors in `plan.md` have closed. Executed by one fresh
`coder`. A fix round runs against this same kickoff. Altitude is execution: it hardens one slice of
the milestone plan into what a `coder` can carry out and a `reviewer` can check. It does not restate
the milestone; it cites `plan.md`, which stays canonical and which the planner never edits. Where
disk disagrees with `plan.md`, the planner records the gap here (Background and grounding) and the
architecture-strategist amends `plan.md` or rules otherwise. Italic lines are instructions to the
planner; delete them from the finished file. -->

## Summary
_The four parts of `.ai-context/templates/writing.md`, "The summary", for a reader with no other
file open. In this section no identifier carries meaning on its own (`.ai-context/templates/writing.md`, "Identifiers")._

**What this is about.**

**Why it matters.**

**What is being done.**

**Expected outcome.**

## Objective
_The slice's Objective from `plan.md`, quoted, then one or two sentences on what it means at the
level of files and behaviour._

## Background and grounding
- **Authoritative plan:** `tasks/<topic>/mNN/plan.md`, S<k>, and the sections of it this slice
  relies on.
- **Research review or impact map:** _path, or "none"._
- **`.ai-context` documents reviewed:** _each with the passage that matters._
- **Sources reviewed:** _source files, scripts, datasets and prior results, each with what was
  confirmed in it and at which sha._
- **Gaps against `plan.md`:** _where the slice's Potential scope, Closed-slice expectations or
  Depends on do not match disk. Each gap states what `plan.md` says, what disk shows, and the
  evidence. "None found" is a valid entry. This is the gap analysis; it is a part of the kickoff,
  not the whole of it._
  _Each gap also states the three things in `.ai-context/templates/writing.md`, "Every problem,
  risk or escalation"._

## In scope
- _Concrete changes, each small enough for a reviewer to tick off._

## Out of scope
- _What a reasonable coder might do here and must not, each with its reason._

## Target files
| File | Change | Why |
|:--|:--|:--|

_A file not in this table is out of scope. A diff touching one is a review finding._

## Expected validation
- **Commands:** _exact, runnable, with the expected result (e.g. "N passed")._
- **Tests added or changed:** _each with what breaks if its assertion fails._
- **Baseline:** _<N> passed at `<sha>`, measured by the planner, or "unmeasured"._
- **Expected count:** _the baseline plus the cases the slice adds, as arithmetic. A new tracked
  file adds the cases a per-file parametrised test collects for it, as
  `tests/test_docs_integrity.py` does._
- **Mutation set:** _for a slice that adds or depends on a protection, one mutation per clause (a
  predicate with `and` or `or` is at least two), each naming the assertion that should fail and on
  what value, run on a copy (`.ai-context/README.md`, "Four standing constraints on proving a
  protection"). If the clauses cannot be enumerated, say so; that is a finding about the design.
  "None", with the reason, is valid only for a slice that neither adds nor depends on a
  protection; a slice that adds one and cannot name its mutations writes the finding above, never
  "None"._

## Method and result-contract impact
- **Methodological choices committed to:** _and the alternatives rejected._
- **Output, schema, data-store or downstream-consumer implications:**
- **Backward-compatibility posture:** _preserved | broken deliberately, with what migrates |
  not applicable._

## Expected result impact
- **Affected outputs or results:**
- **Affected tasks:** _other plans or milestones whose results this moves._
- **Expected magnitude:** _a % range per affected output, or "none"._

_"None" is a prediction, not a default: it means no previously established result moves, and the
reviewer checks for zero deltas against current baselines. A measured delta outside the stated
range is a finding even when the code is correct._

## Dependency and configuration impact
_Packages, config files, environment variables, scheduled tasks, protected surface. "None" is a
valid entry; a new package also needs the owner's approval._

## Acceptance criteria
1. _Each one checkable by a named command or a named read. Together they discharge the slice's
   Closed-slice expectations in `plan.md`; each criterion cites the expectation it serves._

## Analysis and coding constraints
- _The milestone's Constraints and guardrails that bite on this slice, cited by section in
  `plan.md`, plus anything slice-specific. Standing rules (no `git add -A`, no `git stash`, no
  `-q` to pytest) are cited, not restated._

## Deferred or follow-on work
| Item | Kind | Why not in this slice | Trigger |
|:--|:--|:--|:--|

_Kind is "likely new slice" or "deferred". The architecture-strategist carries rows up to
`plan.md`'s Deferred or follow-on work, or adds a slice there._

## Reviewer checkpoints
_The checks this slice's review must make beyond the acceptance criteria. Name the clause most
likely to carry two rules, and say which two._

## Open for the strategist
_Gaps and open items the planner could not settle from `plan.md` and the files, each with a
recommendation. "None" is valid. Each is ruled on in `## Adjudication`._

_Each one states the three things in `.ai-context/templates/writing.md`, "Every problem, risk or
escalation"; a gap carries them from Background and grounding._

_An item you judge goes to the owner under `.ai-context/loop.md`, loop step 9, "Escalation
triggers" also carries, under it, an explanation written to
`.ai-context/templates/elaboration.md`, headed **For the owner**. The architecture-strategist's
stop points at it rather than restating it._

## Adjudication
_Written by the architecture-strategist, not the planner. Each gap and open item with its ruling,
the date, and whether `plan.md` was amended. A trivial resolution is recorded here and listed in
the milestone-close report. One that is not trivial is an escalation (`.ai-context/loop.md`,
"The loop"). The coder is deployed only once this section says "go"._

_Each ruling carries the item's three statements forward and says so if it changes any of them,
as an escalation must (`.ai-context/templates/writing.md`, "Every problem, risk or escalation")._
