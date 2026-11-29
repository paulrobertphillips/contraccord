# <Plan title>

<!-- Template. The contract it serves is `.ai-context/plans.md`, "Plans in `tasks/`".
Root index for one task topic: `tasks/<topic>/index.md`.
Written by `/formulate-plan`, in the architecture-strategist's session. Who writes its Status line,
Milestone index cells, Required next planning step, Deferred work and Resume section after that is
`.ai-context/routing.md`, "The ownership table". It carries cross-milestone state and the milestone table.
All substance for a single milestone belongs in that milestone's `plan.md`, so the two files never
cover the same ground. Italic lines are instructions to whoever fills in the template; delete them
from the finished file. -->

Topic: `<topic>` · Host: <host> · Opened <YYYY-MM-DD> by architecture-strategist
Status: draft, awaiting the owner's approval | approved <date> | closed <date>

## Summary
_The four parts of `.ai-context/templates/writing.md`, "The summary", for a reader with no other
file open. In this section no identifier carries meaning on its own (`.ai-context/templates/writing.md`, "Identifiers")._

**What this is about.**

**Why it matters.**

**What is being done.**

**Expected outcome.**

## Scope
_What this plan changes, by area and file family. What it leaves alone goes in Non-goals._

## Background
_Why now: the finding, incident or idea that opened it, with its source (`.ai-context/ideas/log.md` NNN, a
review, a dated ruling). Every factual claim is cited, measured, or marked unverified._

## Goal
_One paragraph stating the outcome, phrased so that it can be judged met or not met._

## Desired end-state
_What is true at close: files, behaviours, tests, documents. Each item is checkable._

## Analytical direction
- _Methods and conventions to adopt._
- _Approaches to avoid, and why._
- _The line between defensible analysis and overreach: what evidence a conclusion needs here, and
  what this plan must not conclude._

_Every milestone plan inherits this section. A milestone that needs a different method records a
cross-milestone decision; changing method without one is the drift this section exists to stop._

## Milestone index
| Milestone | Folder | Objective | Status |
|:--|:--|:--|:--|
| M1 | `m01/` | <one line> | queued |

_Status moves queued → in flight → complete, or to dropped, and each change is dated in the cell
(`complete 2026-10-20`). `dropped` is a fourth, terminal status. Its reason is recorded as a
cross-milestone decision. This table replaces the Progress table. Dates go in the Status cell, and
the suite baseline goes in the milestone's Validation expectations. A milestone not in the original
sequence gets a new row when it opens, with its Objective prefixed "(added <date>: <cause>)". Rows
are never renumbered or deleted. The Objective stays one line; anything longer belongs in the
milestone's plan. A slice is cited from here as "M<N> S<k>"._

## Cross-task planning rules
_For each cross-cutting concern (protected surface, an invariant, a shared module, another active
plan): the trigger that requires an impact-analyst report before a slice's kickoff. If there
are none, write "None"._

## Recommended stopping rule
_When the plan stops even if milestones remain: the goal is met early, a measurement removes the
reason for the plan, or a finding needs the owner. Keep the cost bound line below as written: no
plan sets a bound of its own._

Cost bound: per milestone, as loop step 9, "The bound on added slices" states.

_A stop brought to the owner states the three things in `.ai-context/templates/writing.md`, "Every
problem, risk or escalation", for the finding or measurement that fired it._

## Risks
_The last three columns are the statements in `.ai-context/templates/writing.md`, "Every
problem, risk or escalation"; "How it arises" takes exactly one of its three categories._

| Risk | Signal it is happening | Response | How it arises | What it costs | Design or edge |
|:--|:--|:--|:--|:--|:--|

## Non-goals
- _Each one with its reason, so it is not re-proposed._

## Required next planning step
_The single next planning act and the gate it waits on. At draft this reads: "M1 plan, after the owner
approves this index and grants permission to formulate it." Rewrite it at every milestone close.
(The gates: `.ai-context/loop.md`, "The loop".)_

## Cross-milestone decisions
_Appended at each milestone close and never edited afterwards. Numbered C<n>. A reversal is a new
entry that names the entry it supersedes._

| ID | Date | Decision | Why | Decided by | Binds |
|:--|:--|:--|:--|:--|:--|

## Deferred work
_Carried up from each closing milestone's "Deferred or follow-on work"._

| Item | From | Why deferred | Trigger to pick up | Disposition |
|:--|:--|:--|:--|:--|

_Disposition is one of: open · taken into M<n> · dropped (<reason>)._

## Follow-on analytical notes
_Optional. Observations outside scope that a later plan may want. These are not commitments._

## Resume
_The schema is `.ai-context/session-record.md`, "The session record". `/resume-plan` and SESSION.md read this
section, so it stays in every index._
