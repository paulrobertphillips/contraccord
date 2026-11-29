# Milestone N - <slug>

<!-- Template. The contract it serves is `.ai-context/plans.md`, "Plans in `tasks/`".
One milestone's working document: `tasks/<topic>/mNN/plan.md`.
Written by the architecture-strategist at this milestone's own boundary: M1 once the root index is
approved, each later milestone once the one before it closes. It is written only at the gate
`.ai-context/loop.md`, "The loop", names for a milestone plan. Who writes its Status line, its slice headings' closed marks and its
`## Adjudication` is `.ai-context/routing.md`, "The ownership table". It is canonical. The planner never
overwrites it; the planner's artifact is `kickoff.md`, defined separately. This file is the
authoritative per-milestone reference for the planner, coder, reviewer and every downstream role.
Italic lines are instructions to whoever fills in the template; delete them from the finished
file. -->

Opened <YYYY-MM-DD> by architecture-strategist, on the owner's permission given <date time>.
Authored at `<sha>`. Index row: `tasks/<topic>/index.md`, M<N>.
Status: drafted, awaiting the owner's approval | approved <date> | closed <date>

## Summary
_The four parts of `.ai-context/templates/writing.md`, "The summary", for a reader with no other
file open. In this section no identifier carries meaning on its own (`.ai-context/templates/writing.md`, "Identifiers")._

**What this is about.**

**Why it matters.**

**What is being done.**

**Expected outcome.**

## Objective
_The index row's one line, expanded: what this milestone delivers and why it comes at this point
in the sequence._

## Decided in this plan
_Optional. Decisions this plan makes that the index does not, numbered `D<n>`. Approving the plan
approves them. A kickoff that finds one cannot hold is an escalation (`.ai-context/loop.md`,
"The loop")._

## Slices
_Analysis or development slices, ordered by dependency and numbered S1, S2, … within this
milestone. Outside this file a slice is cited as "M<N> S<k>". Each slice gets its own folder,
`sNN/`, holding its `kickoff.md` and its review files. Their names are `.ai-context/plans.md`,
"Plans in `tasks/`". One fresh coder executes each slice against its `kickoff.md`. A fix round is
part of its slice and runs against the same kickoff. It gets no new kickoff and no folder of its
own. A slice moves through these phases: kickoff written → adjudicated (go) → coder returned →
review returned → (fix round: coder, review) → closed. Each arrow is a safe point: an on-demand
`/checkpoint` stops at the next one (`.ai-context/session-record.md`, "A `/checkpoint` mid-slice"). When a slice closes (review
APPROVE adjudicated by the architecture-strategist, or the owner declines or defers its fix round), mark
its heading inline: "### S<k> - <slug> — closed <date>, `<sha>`". A slice added after this plan
was authored gets the next free number and an Objective prefixed "(added <date>: <cause>)"; slices
are never renumbered or deleted._

_A verbatim slice (`.ai-context/plans.md`, "What a plan carries", "The verbatim slice") has no
`kickoff.md` and no planner. Its entry carries the two fields marked "verbatim slices only". Its
phases are: go recorded → coder returned → review returned → (fix round: coder, review) → closed.
Before its go is recorded, its SESSION.md row reads `go owed`. Its go, its coder's return and each
review's ruling are recorded in this file's `## Adjudication`, under the slice's heading._

N = <n> planned slices. Slices added beyond N are bounded by loop step 9, "The bound on added slices".

### S1 - <slug>
- **Objective.**
- **Potential scope.** _Files and areas it may touch. "Potential" because kickoff confirms this
  against disk._
- **Exact text.** _Verbatim slices only; omit for any other slice. Each change as exact text,
  quoted, with its file and the existing text it follows or replaces. It stands in for Potential
  scope._
- **Approval.** _Verbatim slices only; omit for any other slice. The owner's approval of that text,
  quoted, with its date._
- **Closed-slice expectations.** _What is true when it closes, each item checkable._
- **Expected value.** _What it buys and why it is worth its cost._
- **Depends on.** none | S<k>

## Acceptance criteria
1. _Each criterion is checkable by a named command, a named read, or a reviewer verdict. A count is
   either measured (with sha and by whom) or labelled as arithmetic._

## Validation expectations
- **Preserve:** _tests and outputs that must keep passing unchanged._
- **Update:** _which ones, and why their expectation moves._
- **Add:** _new tests or checks, each with the protection it adds._
- **Most relevant:** _the result families, files or script outputs to look at first._
- **Suite baseline:** _<N> passed at `<sha>`, measured by <role>; or arithmetic from a named
  measurement; or "unmeasured"._

## Constraints and guardrails
- _Files that must not change._
- _Outputs that must stay byte-identical._
- _Configuration that must not be touched._
- _Commit policy._
- _Cross-milestone decisions this milestone must honour, quoted:_
  > C<n> (<date>, <who>): "<decision as written in index.md>"

_This section quotes decisions, which bind the milestone. Results and facts it relies on go in
Inherited context, so no quote appears in both._

## Inherited context
_Everything this milestone depends on from earlier milestones, quoted in full, each quote followed
by its source, so that no reader has to open the earlier file. Leave out what this milestone does
not need. For M1: "None beyond the index's Analytical direction."_

## Deferred or follow-on work
| Item | Surfaced in | Why not here | Trigger | Disposition |
|:--|:--|:--|:--|:--|

_"Surfaced in" names the slice (S<k>). At close, every row still open is copied to the index's
"Deferred work"._

## Adjudication
_Written by the architecture-strategist at the milestone boundary, once the milestone-close review
returns: each finding with its ruling and the date, and whether this file was amended. A trivial
resolution is recorded here and listed in the milestone-close report, with those in the slices'
kickoffs. One that is not trivial is an escalation (`.ai-context/loop.md`, "The loop")._

_Each finding states the three things in `.ai-context/templates/writing.md`, "Every problem, risk
or escalation", taken from its review where the review gives them. Its ruling carries them forward
and says so if it changes any of them._

_A verbatim slice has no kickoff, so its records are written here as they happen, not at the
milestone boundary: a subsection headed "S<k> (verbatim)", holding its go (the three conditions as
checked), its coder's return with the commit and the suite count, each review's ruling, and any
trivial resolution. The milestone-close report lists those trivial resolutions with the rest._
